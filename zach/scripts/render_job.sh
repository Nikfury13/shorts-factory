#!/usr/bin/env bash
# Renders one 3D Short job on a machine that has ffmpeg, Node, Python and the kit installed
# (the GitHub Actions workflow does that setup). Run from anywhere:
#     bash zach/scripts/render_job.sh <job-folder-name> <stage>
# Stages, in order:  prep  ->  stills  ->  video  ->  finish
#   prep    trims the voiceover, gets word timings, builds src/spec.js
#   stills  one picture per shot into zach/out/<job>/stills
#   video   renders the silent 1080x1920 picture (slow: software WebGL on a CPU runner)
#   finish  adds the voiceover, loudness-matches it, checks the file, makes a contact sheet
# Environment: FPS (default 30)  GL (default swiftshader = software WebGL, works with no GPU)
set -euo pipefail
JOB="${1:?usage: render_job.sh <job-folder-name> <prep|stills|video|finish>}"
STAGE="${2:?usage: render_job.sh <job-folder-name> <prep|stills|video|finish>}"
ZACH="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOBDIR="$ZACH/jobs/$JOB"
ENG="$ZACH/engine"
KIT="$ZACH/kit"
OUT="$ZACH/out/$JOB"
FPS="${FPS:-30}"
export GL="${GL:-swiftshader}"
PY="$KIT/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"
mkdir -p "$OUT"

find_audio() {
  for f in "$JOBDIR"/*; do
    case "${f,,}" in *.mp3|*.wav|*.m4a|*.aac|*.ogg|*.opus|*.flac) echo "$f"; return 0;; esac
  done
  return 1
}

case "$STAGE" in
prep)
  [ -f "$JOBDIR/spec.json" ] || { echo "No spec.json in $JOBDIR"; exit 1; }
  AUDIO="$(find_audio)" || { echo "No audio file in $JOBDIR (add vo.mp3 or vo.wav)"; exit 1; }
  echo "audio: $AUDIO"
  ln -sfn "$KIT/node_modules" "$ENG/node_modules"
  mkdir -p "$ENG/audio"
  D0=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$AUDIO")
  echo "raw audio length: ${D0}s"
  # trim leading silence so the hook lands on frame 1 (same settings as the skill)
  ffmpeg -y -hide_banner -v error -i "$AUDIO" \
    -af "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05" -ac 1 -ar 44100 "$ENG/audio/vo.wav"
  D1=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$ENG/audio/vo.wav")
  echo "trimmed audio length: ${D1}s (Shorts window is 20-40 s)"
  python3 -c "import sys; d=float('$D1'); sys.exit(0 if 18<=d<=45 else 1)" || echo "::warning::Audio is ${D1}s, outside the 18-45 s range for a Short."
  cp "$JOBDIR/spec.json" "$ENG/spec.json"
  cd "$ENG"
  if python3 -c "import json,sys; sys.exit(0 if json.load(open('spec.json')).get('use_transcript') else 1)"; then
    echo "word timings from the recording itself (use_transcript)"
    "$PY" "$KIT/words.py" audio/vo.wav
  else
    python3 plan.py script spec.json
    "$PY" "$KIT/words.py" audio/vo.wav script.json
  fi
  python3 plan.py build spec.json audio/vo.words.json | tee "$OUT/plan.txt"
  cp audio/vo.words.json "$OUT/words.json"
  ;;
stills)
  cd "$ENG"
  node render.mjs stills "$(python3 plan.py times)" "$OUT/stills"
  ;;
video)
  cd "$ENG"
  node render.mjs video "$OUT/silent.mp4" "$FPS"
  ;;
finish)
  cd "$ENG"
  FINAL="$OUT/$JOB.mp4"
  # loudnorm first, then pad with silence so the video (picture runs 0.8 s past the last word) is never cut short
  ffmpeg -y -hide_banner -v error -i "$OUT/silent.mp4" -i "$ENG/audio/vo.wav" -map 0:v -map 1:a \
    -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11,apad" -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$FINAL"
  W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$FINAL")
  H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$FINAL")
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FINAL")
  AUD=$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$FINAL")
  VDUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/silent.mp4")
  ADUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$ENG/audio/vo.wav")
  ST=ok
  [ "$W" = 1080 ] && [ "$H" = 1920 ] || ST="error: size is ${W}x${H}, expected 1080x1920"
  [ -n "$AUD" ] || ST="error: no audio track"
  python3 -c "import sys; sys.exit(0 if float('$VDUR') >= float('$ADUR') else 1)" || ST="error: picture (${VDUR}s) is shorter than the voiceover (${ADUR}s)"
  python3 -c "import sys; d=float('$DUR'); sys.exit(0 if 15<=d<=60 else 1)" || ST="warning: ${DUR}s is outside the Shorts range"
  printf '{"file":"%s.mp4","width":%s,"height":%s,"duration_s":%s,"voiceover_s":%s,"audio_codec":"%s","status":"%s"}\n' "$JOB" "$W" "$H" "$DUR" "$ADUR" "$AUD" "$ST" | tee "$OUT/qc.json"
  # contact sheet: 8 frames across the whole video
  ffmpeg -y -hide_banner -v error -i "$FINAL" -vf "fps=8/${DUR},scale=270:480,tile=4x2" -frames:v 1 "$OUT/sheet.jpg" || true
  TITLE=$(python3 -c "import json; print(json.load(open('spec.json')).get('title',''))")
  printf '%s\n' "$TITLE" > "$OUT/meta.txt"
  case "$ST" in error*) echo "::error::$ST"; exit 1;; esac
  ;;
*)
  echo "unknown stage: $STAGE"; exit 2;;
esac
