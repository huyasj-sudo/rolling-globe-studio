#!/usr/bin/env bash
# Usage: ./build.sh korea   -> out/korea_upsidedown_shorts.mp4
#        ./build.sh imjin   -> out/imjin_supply_shorts.mp4
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$PWD; mkdir -p out
case "${1:-}" in
  korea) D=$ROOT; RENDER=render.py; NAME=korea_upsidedown_shorts ;;
  imjin) D=$ROOT/imjin; RENDER=imjin.py; NAME=imjin_supply_shorts ;;
  *) echo "usage: $0 korea|imjin"; exit 1 ;;
esac
cd "$D"
python3 tts.py "$D"            # narration + word timings -> tts/
python3 "$RENDER" video        # frames -> part*.mp4 (4 processes)
python3 audio.py               # voice + BGM + SFX -> mix.f32
ffmpeg -v error -y -f concat -safe 0 -i parts.txt -f f32le -ar 48000 -ac 1 -i mix.f32 \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ac 2 -shortest -movflags +faststart "$ROOT/out/$NAME.mp4"
echo "-> out/$NAME.mp4"
