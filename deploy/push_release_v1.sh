#!/bin/bash
# 每次審核完推一次站點版本：程式碼 + 最終首頁 + 房間清單
# 用法：deploy/push_release_v1.sh [repo-name]
set -euo pipefail
cd "$(dirname "$0")/.."

REPO="${1:-douyin-laosiji}"
VER="$(date +%Y%m%d-%H%M)"
ROOMS=$(grep -o '"rid"' data/rooms.js | wc -l | tr -d ' ')
MSG="release ${VER}: rooms=${ROOMS}"

# 憑證來源：環境變數 GH_TOKEN，或本機 token 檔（不進對話）
for f in "$HOME/Doubao/.gh_token" "$HOME/.gh_token"; do
  [ -f "$f" ] && export GH_TOKEN="$(cat "$f")" && break
done

if ! gh auth status >/dev/null 2>&1 && [ -z "${GH_TOKEN:-}" ]; then
  echo "缺 GitHub 憑證：請在 mini 建立 PAT 並存到 ~/Doubao/.gh_token（內容只有一行 token）"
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
gh release create "site-${VER}" --title "site-${VER} · rooms=${ROOMS}" \
  --notes "首頁 ${ROOMS} 間；站點快照 index.html 可直接開啟。" >/dev/null 2>&1 || true

SLUG=$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null || echo "")
echo "pushed: ${MSG} | tag=site-${VER} | rooms=${ROOMS}"
if [ -n "$SLUG" ]; then
  echo "REPO:    https://github.com/${SLUG}"
  echo "RELEASE: https://github.com/${SLUG}/releases/tag/site-${VER}"
fi
