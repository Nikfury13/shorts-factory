# Validation record

The package has been checked in the build environment before handoff.

## Passed

- Python syntax compilation for the Shorts Factory scripts and Blender renderer.
- JSON parsing for every repository JSON file.
- Spec normalization for both the new Blender example and the preserved legacy Canvas example.
- Rejection of mixed 2D/3D scene specs and explicit Canvas requests containing 3D scenes.
- Model registry contract check: every object type accepted by the 3D spec has a corresponding Blender builder.
- FFmpeg smoke test for scene transitions, H.264 output, 1080×1920 resolution, 30 fps and ASS caption burn-in.
- GitHub Actions workflow YAML parse and checks for the configured render profile.

## Not run here

Blender is not installed in the packaging environment, so a real Cycles frame render and complete end-to-end MP4 were **not** executed here. The GitHub Actions workflow installs Blender and runs the renderer. The first `workflow_dispatch` run with empty inputs renders `examples/demo.json`; inspect its contact sheet and logs before treating the visual output as approved.

The renderer uses procedural Blender meshes, materials, lighting, camera animation and keyframed effects. It does not currently run a full fluid-dynamics simulation or automatically download third-party photorealistic assets.
