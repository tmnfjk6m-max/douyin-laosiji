#!/bin/bash
# 每次審核完推一次站點版本：程式碼 + 最終首頁 + 房間清單
# 用法：deploy/push_release_v1.sh [repo-name]
set -euo pipefail
cd "$(dirname "$0")/.."

REPO="${1:-douyin-laosiji}"
VER="$(date +%Y%m%d-%H%M)"
ROOMS=$(grep -o '"rid"' data/rooms.js | wc -l | tr -d ' ')
MSG="release ${VER}: rooms=${ROOMS}"

if ! gh auth status >/dev/null 2>&1; then
  echo "尚未登入 GitHub，請先執行： gh auth login --hostname github.com --web --git-protocol https"
  exit 1
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  gh repo create "$REPO" --public --source=. --remote=origin --description "抖音直播間抽幀打分索引頁（公開版：只含程式碼與站點快照）"
fi

git add -A
git add -f index.html data/rooms.js
git commit -m "$MSG" || echo "（無變更，仍打標籤）"
git push origin HEAD:main
git tag "site-${VER}" 2>/dev/null || true
git push origin "site-${VER}" 2>/dev/null || true
echo "pushed: ${MSG} | tag=site-${VER} | rooms=${ROOMS}"
