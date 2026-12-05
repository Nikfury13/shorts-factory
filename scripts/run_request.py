#!/usr/bin/env python3
"""Entry point used by the GitHub workflow. Works out what was asked (issue, manual run or a pushed requests/*.json),
makes the spec (own JSON, or topic -> LLM), renders every Short, and writes out/results.json + out/comment.md."""
import json, os, re, subprocess, sys, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import spec_tools, write_spec  # noqa: E402

OUT = ROOT / "out"


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "short"
    return s


def parse_issue_form(body):
    sec = {}
    for m in re.finditer(r"^### (.+?)\n+(.*?)(?=^### |\Z)", body or "", re.S | re.M):
        v = m.group(2).strip()
        sec[m.group(1).strip().lower()] = "" if v in ("_No response_", "") else v
    return sec


def strip_fence(t):
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    return (m.group(1) if m else t).strip()


def jobs_from_event():
    ev = os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch"); jobs = []
    if ev == "issues":
        payload = json.load(open(os.environ["GITHUB_EVENT_PATH"])); issue = payload["issue"]
        sec = parse_issue_form(issue.get("body") or "")
        topic = sec.get("topic") or re.sub(r"^\[short\]\s*", "", issue["title"], flags=re.I).strip()
        own = strip_fence(next((v for k, v in sec.items() if "spec" in k), ""))
        theme = sec.get("look") or None
        theme = theme.split()[0].lower() if theme and theme.split()[0].lower() in spec_tools.THEMES else None
        jobs.append({"slug": f"issue-{issue['number']}-{slugify(topic)}", "topic": topic, "spec_text": own, "theme": theme})
    elif ev == "push":
        before, after = os.environ.get("BEFORE", ""), os.environ.get("AFTER", "HEAD")
        cmd = ["git", "diff", "--name-only", "--diff-filter=AM", before, after, "--", "requests/*.json"] if before and set(before) != {"0"} else ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "--diff-filter=AM", after, "--", "requests/*.json"]
        files = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT).stdout.split()
        for f in files[:5]:
            jobs.append({"slug": slugify(Path(f).stem), "spec_text": (ROOT / f).read_text()})
    else:
        topic, own = os.environ.get("INPUT_TOPIC", "").strip(), strip_fence(os.environ.get("INPUT_SPEC", ""))
        theme = os.environ.get("INPUT_THEME") or None
        if own: jobs.append({"slug": "manual-" + slugify(topic or "spec"), "spec_text": own})
        elif topic: jobs.append({"slug": "manual-" + slugify(topic), "topic": topic, "theme": theme})
        else: jobs.append({"slug": "demo", "spec_text": (ROOT / "examples" / "demo.json").read_text()})
    return jobs


def main():
    OUT.mkdir(exist_ok=True); results, lines, failed = [], [], False
    for job in jobs_from_event():
        d = OUT / job["slug"]; d.mkdir(parents=True, exist_ok=True)
        try:
            if job.get("spec_text"):
                raw = spec_tools.extract_json(job["spec_text"]) if not job["spec_text"].lstrip().startswith("{") else json.loads(job["spec_text"])
                if job.get("theme") and "theme" not in raw: raw["theme"] = job["theme"]
            else:
                print(f"writing a script for: {job['topic']}")
                raw = write_spec.write_spec(job["topic"], job.get("theme"))
            spec_path = d / f"{job['slug']}.spec.json"; spec_path.write_text(json.dumps(raw, indent=2, ensure_ascii=False))
            tts = os.environ.get("TTS_PROVIDER", "auto")
            subprocess.run([sys.executable, str(HERE / "make_short.py"), str(spec_path), "--out", str(d / "render"), "--tts", tts], check=True)
            mp4 = next((d / "render").glob("*.mp4")); qc = json.loads((d / "render" / "qc.json").read_text()); meta = (d / "render" / "meta.txt").read_text()
            final = d / f"{job['slug']}.mp4"; mp4.rename(final); (d / "render" / "thumb.jpg").rename(d / "thumb.jpg"); (d / "render" / "sheet.jpg").rename(d / "sheet.jpg")
            (d / "meta.txt").write_text(meta)
            results.append({"slug": job["slug"], "mp4": str(final.relative_to(ROOT)), "qc": qc, "title": meta.splitlines()[0]})
            lines.append(f"**{meta.splitlines()[0]}**\n- {qc['duration_s']} s, {qc['resolution']}, {qc['fps']} fps, voice: {qc['voice']}, QC: {qc['status']}"
                         + ("".join(f"\n- warning: {w}" for w in qc["warnings"])) + f"\n\n{meta}")
            subprocess.run(["rm", "-rf", str(d / "render")])
        except Exception as e:
            failed = True; traceback.print_exc()
            msg = str(e) if isinstance(e, (spec_tools.SpecError, write_spec.NoKey, RuntimeError, ValueError)) else f"{type(e).__name__}: {e}"
            lines.append(f"**Failed: {job['slug']}**\n\n{msg}")
    (OUT / "results.json").write_text(json.dumps(results, indent=2)); (OUT / "comment.md").write_text("\n\n---\n\n".join(lines) + "\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
