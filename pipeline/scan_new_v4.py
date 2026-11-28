#!/usr/bin/env python3
"""把採集到的房間抽幀打分，挑出「肩/腹/腿三段皆非 0」的合格房間。

用法：python3 scan_new_v1.py --rooms run/cat_v2.json --out run/hits_v1.json \
        [--min 0.0] [--limit 0] [--ff 8] [--sc 6]

輸出每筆：owner_id/web_rid/nickname/title/stream/sh/be/le/mx/t1/frames
"""
import argparse, json, os, statistics as st, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
BASE = os.getcwd()
os.chdir(SITE)          # models/ 與 data/ 皆相對於站根目錄
sys.path.insert(0, HERE)
import importlib  # noqa: E402
scorer_mod = 'segments_v2'
for _i, _a in enumerate(sys.argv[:-1]):
    if _a == '--scorer':
        scorer_mod = 'segments_' + sys.argv[_i + 1]
seg = importlib.import_module(scorer_mod)  # noqa: E402

TMP = '/tmp/scan'


def seen_ids():
    seen = set()
    rooms_js = os.path.join(SITE, 'data', 'rooms.js')
    if os.path.exists(rooms_js):
        data = json.loads(open(rooms_js, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
        for r in data:
            seen.add(str(r.get('id')))
    # 舊實驗已抽過幀的房間，避免重工
    shots = os.path.expanduser('~/Doubao/live_shots/shots')
    if os.path.isdir(shots):
        for f in os.listdir(shots):
            rid = f.split('_')[0]
            if rid.isdigit():
                seen.add(rid)
    return seen


def grab(r):
    rid = str(r['web_rid'])
    d = f'{TMP}/{rid}'
    if len([f for f in os.listdir(d)] if os.path.isdir(d) else []) >= 3:
        return rid, d, True
    os.makedirs(d, exist_ok=True)
    try:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', r['stream'],
                        '-vf', 'fps=1.5,scale=720:-2', '-frames:v', '3', f'{d}/%02d.jpg'],
                       timeout=45, capture_output=True)
    except Exception:
        pass
    n = len(os.listdir(d)) if os.path.isdir(d) else 0
    return rid, d, n >= 2


def score_room(item):
    rid, d = item
    vals = {'shoulder': [], 'belly': [], 'leg': []}
    last = None
    for f in sorted(os.listdir(d))[:3]:
        r = seg.analyze(f'{d}/{f}', f'{d}/ann', rid)
        if not r or not r.get('ok') or r.get('reject'):
            continue  # v16: 飽和/零段等硬約束幀直接丟棄
        last = r
        for k in vals:
            if isinstance(r.get(k), (int, float)):
                vals[k].append(r[k])
    if last is None:
        return rid, None
    out = {}
    for k, v in vals.items():
        out[k] = round(st.median(v), 3) if v else 0
        out[k + '_max'] = round(max(v), 3) if v else 0
    out['t1'] = round(0.4 * last.get('frame_ok', 0) + 0.35 * last.get('front', 0) + 0.25 * last.get('light', 0), 3)
    out['mx'] = max(out['shoulder'], out['belly'], out['leg'])
    return rid, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rooms', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--min', type=float, default=0.0)
    # 硬約束（使用者 2026-11-28 定）：腿部數據必須落在 0.01~0.30（含端點）
    ap.add_argument('--leg-min', type=float, default=0.01)
    ap.add_argument('--leg-max', type=float, default=0.30)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--ff', type=int, default=8)
    ap.add_argument('--sc', type=int, default=6)
    ap.add_argument('--scorer', default='v2', choices=['v2','v3','v4','v5','v6','v7','v8','v9','v10','v11','v12','v13','v14','v15','v16'])
    ap.add_argument('--allow-upper', action='store_true')
    ap.add_argument('--upper-sh', type=float, default=0.35)
    ap.add_argument('--upper-be', type=float, default=0.15)
    ap.add_argument('--allow-lower', action='store_true')
    ap.add_argument('--lower-leg', type=float, default=0.35)
    ap.add_argument('--allow-shoulder', action='store_true')
    ap.add_argument('--sh-min', type=float, default=0.60)
    a = ap.parse_args()

    a.rooms = a.rooms if os.path.isabs(a.rooms) else os.path.join(BASE, a.rooms)
    a.out = a.out if os.path.isabs(a.out) else os.path.join(BASE, a.out)
    rooms = json.load(open(a.rooms, encoding='utf-8'))
    seen = seen_ids()
    cand = [r for r in rooms if str(r.get('web_rid')) not in seen and r.get('stream')]
    if a.offset:
        cand = cand[a.offset:]
    if a.limit:
        cand = cand[:a.limit]
    print(f'candidates={len(cand)} (total {len(rooms)}, seen {len(seen)})', flush=True)
    os.makedirs(TMP, exist_ok=True)

    with ThreadPoolExecutor(a.ff) as ex:
        got = list(ex.map(grab, cand))
    ok = [(rid, d) for rid, d, good in got if good]
    by_rid = {str(r['web_rid']): r for r in cand}
    print(f'frames_ok={len(ok)}', flush=True)

    hits = []
    rejected_leg = 0
    with ThreadPoolExecutor(a.sc) as ex:
        for idx, (rid, res) in enumerate(ex.map(score_room, ok), 1):
            if not res:
                continue
            # 硬約束（使用者 2026-11-28 定）：腿部數據一定要在 0.01~0.3 之間，超出即淘汰
            # 放在所有 tier 分支之前，upper/lower/shoulder 變通也不得繞過
            if not (a.leg_min <= res.get('leg_max', 0) <= a.leg_max):
                rejected_leg += 1
                continue
            if a.allow_upper:
                if res['shoulder_max'] < max(a.min, a.upper_sh) or res['belly_max'] < max(a.min, a.upper_be):
                    continue
                res['tier'] = 'full' if res.get('leg_max', 0) > a.min else 'upper'
            if a.allow_lower and res.get('leg_max', 0) >= a.lower_leg and res['shoulder_max'] >= max(a.min, 0.30):
                base = by_rid.get(rid, {})
                hits.append({**{k: base.get(k) for k in ('owner_id', 'web_rid', 'nickname', 'title', 'cover', 'stream', 'user_count_str')},
                             **res, 'tier': 'lower'})
                continue
            if a.allow_shoulder and res['shoulder_max'] >= a.sh_min and res['belly_max'] <= a.min and res['leg_max'] <= a.min:
                base = by_rid.get(rid, {})
                hits.append({**{k: base.get(k) for k in ('owner_id', 'web_rid', 'nickname', 'title', 'cover', 'stream', 'user_count_str')},
                             **res})
                continue
            if (not a.allow_upper) and min(res['shoulder_max'], res['belly_max'], res['leg_max']) <= a.min:
                continue
            base = by_rid.get(rid, {})
            hits.append({**{k: base.get(k) for k in ('owner_id', 'web_rid', 'nickname', 'title', 'cover', 'stream', 'user_count_str')},
                         **res})
            if idx % 25 == 0:
                print(f'scanned {idx}/{len(ok)} hits={len(hits)}', flush=True)
    json.dump(hits, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'DONE scanned={len(ok)} hits={len(hits)} leg_out_of_range={rejected_leg} -> {a.out}', flush=True)


if __name__ == '__main__':
    main()
