#!/usr/bin/env python3
"""Fast offline checks for the Shorts Factory spec and renderer contract."""
from __future__ import annotations
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import spec_tools  # noqa: E402


def fail(message: str) -> None:
    raise SystemExit("SELF-TEST FAILED: " + message)


def main() -> None:
    demo3d = spec_tools.normalize(json.loads((ROOT / "examples" / "3d-unbreakable-bottle.json").read_text()))
    if demo3d["render_engine"] != "blender":
        fail("3D example did not select Blender")
    if len(demo3d["scenes"]) != 8 or not all(s["type"] == "cinematic3d" for s in demo3d["scenes"]):
        fail("3D example scene count/types are inconsistent")
    if not demo3d["scenes"][1].get("elements"):
        fail("3D example does not exercise secondary-object composition")

    legacy = spec_tools.normalize(json.loads((ROOT / "examples" / "cinematic-demo.json").read_text()))
    if legacy["render_engine"] != "canvas":
        fail("legacy example did not select Canvas")

    mixed = {"render_engine": "auto", "scenes": [
        {"type": "cinematic3d", "object": "bottle", "say": "one"},
        {"type": "title", "say": "two"},
        {"type": "cinematic3d", "object": "molecule", "say": "three"},
    ]}
    try:
        spec_tools.normalize(mixed)
    except spec_tools.SpecError:
        pass
    else:
        fail("mixed Canvas/Blender scenes were not rejected")

    forced_canvas = {"render_engine": "canvas", "scenes": [
        {"type": "cinematic3d", "object": "beaker", "say": "one"},
        {"type": "cinematic3d", "object": "molecule", "say": "two"},
        {"type": "cinematic3d", "object": "atom", "say": "three"},
    ]}
    try:
        spec_tools.normalize(forced_canvas)
    except spec_tools.SpecError:
        pass
    else:
        fail("explicit Canvas engine accepted 3D scenes")

    # Ensure every object name accepted by the normalizer has a Blender builder.
    source = (ROOT / "engine" / "blender" / "render_short.py").read_text()
    tree = ast.parse(source)
    builder_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "OBJECT_BUILDERS" for t in node.targets):
            if isinstance(node.value, ast.Dict):
                builder_names = {k.value for k in node.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
    allowed = {"bottle", "beaker", "testtube", "molecule", "atom", "dna", "sun", "blackhole", "planet", "earth", "moon", "cell", "heart", "brain", "skull", "gear", "rocket", "car", "house", "tree", "hourglass", "mountain", "volcano", "microscope", "phone", "book", "microchip", "magnet", "lightbulb", "satellite", "wind_turbine", "person", "cat", "dog", "bird", "fish", "dinosaur", "airplane", "ship", "train", "cube", "sphere", "generic"}
    if not allowed.issubset(builder_names):
        fail("one or more allowed object types have no Blender model builder: " + ", ".join(sorted(allowed - builder_names)))

    # Compile all Python source without importing Blender in this offline environment.
    for path in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "scripts" / "blender").glob("*.py")) + list((ROOT / "engine" / "blender").glob("*.py")):
        compile(path.read_text(encoding="utf-8"), str(path), "exec")

    print("SELF-TEST PASS: 3D specs, legacy specs, mixed-engine rejection, explicit-engine validation, secondary objects, model registry, Python syntax")


if __name__ == "__main__":
    main()
