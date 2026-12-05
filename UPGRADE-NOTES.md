# Shorts Factory 3D upgrade

This package contains the updated repository and the companion Claude `shorts` skill.

## Install the GitHub repository update

1. Download and extract `shorts-factory-best.zip`.
2. Back up your existing repository folder first.
3. Copy the contents of the extracted `shorts-factory` folder into your local clone of `Nikfury13/shorts-factory`, allowing the updated files to replace the old versions. Keep the `.git` directory in your local clone; it is not included in this ZIP.
4. Commit and push the changes to `main`.
5. In GitHub, open **Actions → Render Short → Run workflow** and leave topic/spec empty. This renders the included Blender demo. Review the logs, contact sheet and video before using the pipeline for regular uploads.

## Install the Claude skill

Upload `shorts-skill-best.zip` as the companion Claude skill. It contains `shorts/SKILL.md`. Authorize your GitHub connector for the repository if you want Claude to submit specs directly. Otherwise, the skill will return JSON for the New Short issue form.

## Compatibility

Existing Canvas requests and their scene types are retained. New default requests use Blender/Cycles and `cinematic3d` scenes. A single video cannot mix both renderers.

## Important validation note

Static checks and FFmpeg transition/caption smoke tests passed in the packaging environment. Blender itself was not installed there, so the first GitHub Actions run is the first real Cycles-render test. See `docs/VALIDATION.md`.
