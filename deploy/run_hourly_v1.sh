#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
# 每小時任務入口：跑一輪採集 → 複製成品到 iCloud「交接/抖音老司机」
SITE="$HOME/DoubaoWork/douyin-laosiji"
PY="$HOME/.venvs/douyin39/bin/python"
ICL="$HOME/Library/Mobile Documents/com~apple~CloudDocs/交接/抖音老司机"
cd "$SITE" || exit 1
ARGS=("$@")
if [ ${#ARGS[@]} -eq 0 ]; then ARGS=(--want 5 --cats 22 --max-batches 3); fi
"$PY" pipeline/hourly_run_v3.py "${ARGS[@]}" >> /tmp/douyin_hourly_mini.log 2>&1
mkdir -p "$ICL"
cp -f index.html "$ICL/index.html" 2>/dev/null
cp -f data/rooms.js "$ICL/rooms.js" 2>/dev/null
cp -f docs/hourly_log.tsv "$ICL/hourly_log.tsv" 2>/dev/null
echo "$(date -Iseconds) synced -> $ICL" >> /tmp/douyin_hourly_mini.log
