# 抖音老司机 · Mac mini 定時部署（v1）

目標：每小時掃分類頁，找到 5 間「肩／腹／腿三段皆非 0」的房間，併入站內並重建首頁。

## 一鍵安裝
```bash
bash deploy/setup_v1.sh
```
會做四件事：建 venv（~/.venvs/douyin）→ 裝 mediapipe/opencv/pillow → 自檢模型 → 寫入 crontab（每小時 :07）。

## 手動驗一次（不寫 cron）
```bash
~/.venvs/douyin/bin/python pipeline/hourly_run_v2.py --want 5 --cats 15 --max-batches 4
```

## 參數
- `--want 5`：目標命中數（達標就停）
- `--cats 15`：每批掃幾個分類頁（15 頁 ≈ 225 張卡 ≈ 150 位新主播 ≈ 5 命中）
- `--max-batches 4`：最多續抓幾批
- `--budget 2400`：總秒數上限

## 游標與日誌
- `run/cursor.json`：下一個要掃的分類 id（自動輪替 1..400）
- `docs/hourly_log.tsv`：每次執行結果（cards / scanned / hit / added / total）
- crontab 日誌：`/tmp/douyin_hourly_mini.log`

## 注意
- 必須在站根目錄執行（`models/` 用相對路徑）
- 首次執行 mediapipe 會下載/初始化數十秒，屬正常

## 實測結果（Mac mini，2026-11-27）
- 22 個分類頁 → 260 張卡 → 232 間可掃 → **8 間命中**，全程 215 秒
- 目標 5 間/小時：一批就超標；`--cats 15` 約 3 間，需要兩批
- 成品自動複製到 iCloud「交接/抖音老司机」：`index.html`、`rooms.js`、`hourly_log.tsv`

## 排程踩坑（已解）
- **不要用 cron**：macOS TCC 會回 `Operation not permitted`，腳本根本跑不起來
- **不要用 uv 版 python**：launchd 下 `python -c print` 會卡死（0 CPU）
- 正解：`/usr/bin/python3`（3.9.6）建 venv `~/.venvs/douyin39` ＋ LaunchAgent `~/Library/LaunchAgents/com.chenhaowei.laosiji.plist`（每小時 :07）
- 檢查：`launchctl print gui/$(id -u)/com.chenhaowei.laosiji | grep state`；日誌 `/tmp/douyin_hourly_mini.log`
