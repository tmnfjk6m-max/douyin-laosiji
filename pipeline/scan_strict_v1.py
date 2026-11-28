#!/usr/bin/env python3
"""v17 严格筛选：要求「同一帧内」肩/腹/腿三段同时达标，且多帧一致。

问题（v15）：per-room 取三段各自的 max（甚至跨帧），会拼出 mx=1.00 的假高分：
  A 帧露肩、B 帧露腹、C 帧露腿 → 汇总 sh=1.0 be=1.0 le=1.0，实际没有一帧同时露。
本脚本逐帧独立判定，只保留「帧内三段齐全」的帧，再用合格帧的中位数当房间分。

规则：
  单帧合格 = 肩≥TH 且 腹≥TH 且 腿≥TH 且 三段<0.95（非饱和）且无 reject
  房间合格 = 合格帧数 ≥ MINFRAMES（默认 2/3）

用法：
  python3 pipeline/scan_strict_v1.py --rooms run/cat_new_v2_f.json \
      --out run/strict_hits_v1.json [--th 0.30] [--minframes 2] [--scorer v16]
"""
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
BASE = os.getcwd()
os.chdir(SITE)
sys.path.insert(0, HERE)
import importlib

FRAMES = '/tmp/scan'


def frames_of(rid):
    d = f'{FRAMES}/{rid}'
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d))
            if f.endswith('.jpg') and '_ann' not in f and '_shoulder' not in f
            and '_belly' not in f and '_leg' not in f and '_thigh' not in f and '_shin' not in f]


def work(item, th):
    r, seg = item
    rid = str(r.get('web_rid'))
    fs = frames_of(rid)[:3]
    per, good = [], 0
    for p in fs:
        a = seg.analyze(p, '/tmp/strict', rid)
        if not a or not a.get('ok') or a.get('reject'):
            per.append(None)
            continue
        sh, be = a.get('shoulder', 0), a.get('belly', 0)
        le = max(a.get('leg', 0), a.get('shin', 0))
        rec = {'sh': sh, 'be': be, 'le': le}
        per.append(rec)
        if min(sh, be, le) >= th and max(sh, be, le) < 0.95:
            good += 1
    okframes = [x for x in per if x]
    if not okframes:
        return None
    def med(k):
        vs = sorted(x[k] for x in okframes)
        n = len(vs)
        return vs[n // 2] if n % 2 else round((vs[n // 2 - 1] + vs[n // 2]) / 2, 3)
    return {
        'owner_id': r.get('owner_id'), 'web_rid': rid,
        'nickname': r.get('nickname'), 'title': r.get('title'), 'stream': r.get('stream'),
        'user_count_str': r.get('user_count_str'),
        'good_frames': good, 'n_frames': len(fs),
        'shoulder': med('sh'), 'belly': med('be'), 'leg': med('le'),
        'shoulder_max': max(x['sh'] for x in okframes),
        'belly_max': max(x['be'] for x in okframes),
        'leg_max': max(x['le'] for x in okframes),
        'mx': max(med('sh'), med('be'), med('le')),
        'per_frame': per,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rooms', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--th', type=float, default=0.30)
    ap.add_argument('--minframes', type=int, default=2)
    ap.add_argument('--scorer', default='v16')
    ap.add_argument('--ff', type=int, default=6)
    a = ap.parse_args()
    a.rooms = a.rooms if os.path.isabs(a.rooms) else os.path.join(BASE, a.rooms)
    a.out = a.out if os.path.isabs(a.out) else os.path.join(BASE, a.out)
    seg = importlib.import_module('segments_' + a.scorer)

    rooms = json.load(open(a.rooms, encoding='utf-8'))
    cand = [r for r in rooms if r.get('stream') and os.path.isdir(f'{FRAMES}/{r.get("web_rid")}')]
    print(f'candidates_with_frames={len(cand)} th={a.th} minframes={a.minframes}', flush=True)
    with ThreadPoolExecutor(a.ff) as ex:
        out = list(ex.map(lambda r: work((r, seg), a.th), cand))
    res = [x for x in out if x and x['good_frames'] >= a.minframes]
    res.sort(key=lambda x: (-x['mx'], -x.get('good_frames', 0)))
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 分布摘要
    allok = [x for x in out if x]
    print(f'scored={len(allok)} strict_hits={len(res)} -> {a.out}', flush=True)
    for th_label, cond in [('good>=3', lambda x: x['good_frames'] >= 3),
                           ('good==2', lambda x: x['good_frames'] == 2),
                           ('good==1', lambda x: x['good_frames'] == 1),
                           ('good==0', lambda x: x['good_frames'] == 0)]:
        print(f'  {th_label}: {sum(1 for x in allok if cond(x))}', flush=True)


if __name__ == '__main__':
    main()
