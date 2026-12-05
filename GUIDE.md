# Shorts Factory: A to Z guide

**What you get:** you give a topic, GitHub's servers render a finished 40-45 s vertical MP4 (voice, captions, music, effects) and
post it in your repo under **Releases** (and in the issue). Your Claude usage limit is not touched by the video work.

There are two ways to start a Short. Pick whichever you like per Short:

* **Path A, with Claude (tiny usage):** you say `/shorts <topic>`. Claude only writes a ~1 KB script file and sends it to GitHub. No rendering, no iterations, so it costs a few percent of what a full render in chat costs.
* **Path B, without Claude (zero usage):** you open a GitHub issue with just a topic. A free Gemini key writes the script. You never open Claude.

---

## Part 1. One-time setup on GitHub (about 5 minutes)

1. **Revoke the token you pasted in chat.** Go to <https://github.com/settings/tokens>, find the token, press **Delete**. (Anyone who saw it could control your account. Never paste tokens anywhere. Nothing below needs one.)
2. Open the repo **Nikfury13/shorts-factory** (private; it is already created and filled). Click the **Actions** tab. If GitHub shows a green button "I understand my workflows, go ahead and enable them", press it.
3. **Settings > Actions > General > Workflow permissions**: choose **Read and write permissions**, press **Save**.
4. **Test it:** **Actions > Render Short > Run workflow**, leave both boxes empty, press the green **Run workflow** button. After about 8-12 minutes (the first run is slower: it downloads the voice model) open **Releases** on the repo's front page. The demo Short about cats is there as an MP4. Download it and check it plays.

## Part 2. Path B setup (the zero-Claude path)

5. Get a free key: <https://aistudio.google.com/apikey> > **Create API key**. Copy it.
6. In the repo: **Settings > Secrets and variables > Actions > New repository secret**. Name: `LLM_API_KEY`. Secret: paste the key. Save.
7. Make a Short: GitHub app or website > your repo > **Issues > New issue > New Short** > write a topic (for example `Why is the sky blue?`) > pick a look > **Submit new issue**.
   The bot comments "Rendering started", then about 8-10 minutes later posts the download link and the title, description and hashtags.

## Part 3. Connect Claude (Path A)

8. In Claude: **Settings > Capabilities**, switch on **Code execution and file creation** (skills need it).
9. **Customize (or Settings) > Skills > + > Upload a skill**, choose `shorts-skill.zip`, make sure its switch is on.
10. **Settings > Connectors**: add the **GitHub** connector, sign in as Nikfury13, and allow it on the repo `shorts-factory`.
    If your Claude plan only offers a read-only GitHub connector, that is fine: Claude will print the script and you paste it into the issue form (**New Short > "Paste a ready-made spec"**). That path needs no AI key either.
11. Use it: in any chat type `/shorts why do cats always land on their feet`. Claude replies with 1-3 lines. Your MP4 appears in **Releases** about 8-10 minutes later. Install the GitHub mobile app and turn on notifications to get pinged.

## Everyday use (cheat sheet)

| I want | Do this |
|---|---|
| A Short, no Claude at all | GitHub > Issues > New Short > topic > Submit |
| A Short with Claude's writing | Claude: `/shorts <topic>` |
| To control the script exactly | New Short > paste your own JSON (format in `docs/SPEC.md`) |
| Another look | Pick the **Look** (bright, night, sunset, paper, mint) in the form, or set `"theme"` in the JSON |
| A different voice | Repo **Settings > Secrets and variables > Actions > Variables**: `TTS_VOICE` = `af_heart`, `bf_emma`, `bm_george` ... (default `am_michael`) |
| To download | **Releases** > newest > the `.mp4` (also in the issue comment) |

## Limits and costs
* Private repo: 2,000 free Actions minutes per month. A Short takes roughly 8-12 minutes, so about 150-200 Shorts per month.
* Gemini free tier has daily request limits; one Short uses one request.
* Only issues opened by **you** with a title starting `[short]` are rendered, so strangers can never spend your minutes.

## If something goes wrong
| Symptom | Fix |
|---|---|
| Issue comment says "No LLM_API_KEY" | Do step 5-6, or paste a spec instead of a topic |
| Run is red in Actions | Open the run, click the red step, read the last 20 lines. Most failures are a bad spec; the issue comment says which field |
| "Resource not accessible by integration" | Do step 3 (Read and write permissions) |
| Voice sounds robotic | The free Kokoro voice failed and the backup voice was used. Re-run; if it keeps happening, set variable `TTS_PROVIDER` = `edge` |
| Too long or too short | Aim for 105-125 words of narration in total; the renderer already adjusts the voice speed to land near 43 s |

## Connecting Claude to your GitHub so it can work in the repo
In Claude, **Settings > Connectors > GitHub > Connect**. That is a sign-in with GitHub (OAuth), never a token you paste. Pick **Only select repositories** and choose `shorts-factory`. Claude can then read, edit and commit files in it. To remove access later: <https://github.com/settings/applications>.

## What is inside
`engine/` frame renderer (HTML canvas + Chromium) | `scripts/` voice, audio, spec checking, render driver | `docs/SPEC.md` script format | `examples/demo.json` demo | `.github/` the workflow and the issue form.
