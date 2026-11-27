#!/bin/bash
set -e
SITE="$(cd "$(dirname "$0")/.." && pwd)"
for cand in /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 \
  "$HOME/.local/share/uv/python/cpython-3.12.16-macos-aarch64-none/bin/python3" \
  "$HOME/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3" \
  "$HOME/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/bin/python3"; do
  [ -x "$cand" ] && PY3="$cand" && break
done
PY3="${PY3:-$(command -v python3)}"
VENV="$HOME/.venvs/douyin"

echo "站台：$SITE"
echo "基底 python：$PY3"
"$PY3" -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q mediapipe opencv-python-headless pillow numpy

echo "自檢模型…"
cd "$SITE"
"$VENV/bin/python" - <<'PY'
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision
vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=mpp.BaseOptions(model_asset_path='models/selfie_multiclass.tflite'),
    output_category_mask=True, running_mode=vision.RunningMode.IMAGE))
print('segmenter ok')
PY

LINE="7 * * * * cd \"$SITE\" && \"$VENV/bin/python\" pipeline/hourly_run_v2.py --want 5 --cats 15 --max-batches 4 >> /tmp/douyin_hourly_mini.log 2>&1"
( crontab -l 2>/dev/null | grep -v 'hourly_run_v2.py' ; echo "$LINE" ) | crontab -
echo "已寫入 crontab：" && crontab -l | tail -1
