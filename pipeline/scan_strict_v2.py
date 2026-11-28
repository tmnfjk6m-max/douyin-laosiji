#!/usr/bin/env python3
"""v17b 逐部位持续露膚判準（取代「三段各自取 max 再拼接」）。

要点：
  1. 不跨帧拼接：每个部位单独看 3 帧，房间分 = 中位数（缺帧/饱和段记 0）
  2. 「持续」：该部位至少 2/3 帧 ≥ TH 才算真露
  3. 饱和段（≥0.95）视为不可信，记 0；reject 帧仍记录但段值按 0
通过条件（任一）：
  A) 单部位：中位数 ≥ --hi(0.40) 且 ≥2 帧 ≥ TH
  B) 双部位：两部位中位数 ≥ --mid(0.25) 且各 ≥2 帧 ≥ TH

用法：python3 pipeline/scan_strict_v2.py --rooms run/cat_new_v2_f.json \
        --out run/strict_hits_v2.json [--th 0.30 --hi 0.40 --mid 0.25 --scorer v16]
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
    keep = []
    for f in sorted(os.listdir(d)):
        if not f.endswith('.jpg'):
            continue
        if any(t in f for t in ('_ann', '_shoulder', '_belly', '_leg', '_thigh', '_shin')):
            continue
        keep.append(os.path.join(d, f))
    return keep[:3]


def med(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else round((s[n // 2 - 1] + s[n // 2]) / 2, 3)


def work(item):
    r, seg = item
    rid = str(r.get('web_rid'))
    fs = frames_of(rid)
    parts = {'sh': [], 'be': [], 'le': []}
    per = []
    for p in fs:
        a = seg.analyze(p, '/tmp/strict2', rid)
        if not a or not a.get('ok'):
            rec = {'sh': 0, 'be': 0, 'le': 0}
        else:
            sh = a.get('shoulder', 0) or 0
            be = a.get('belly', 0) or 0
            le = max(a.get('leg', 0) or 0, a.get('shin', 0) or 0, a.get('thigh', 0) or 0)
            rec = {'sh': 0 if sh >= 0.95 else sh, 'be': 0 if be >= 0.95 else be,
                   'le': 0 if le >= 0.95 else le}
        per.append(rec)
        for k in parts:
            parts[k].append(rec[k])
    if not per:
        return None
    m = {k: med(v) for k, v in parts.items()}
    return {
        'owner_id': r.get('owner_id'), 'web_rid': rid, 'nickname': r.get('nickname'),
        'title': r.get('title'), 'stream': r.get('stream'), 'user_count_str': r.get('user_count_str'),
        'shoulder': m['sh'], 'belly': m['be'], 'leg': m['le'], 'per_frame': per,
        'mx_frame': max((max(x.values()) for x in per), default=0),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rooms', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--th', type=float, default=0.30)
    ap.add_argument('--hi', type=float, default=0.40)
    ap.add_argument('--mid', type=float, default=0.25)
    ap.add_argument('--scorer', default='v16')
    ap.add_argument('--ff', type=int, default=6)
    ap.add_argument('--leg-review', type=float, default=0.5, help='腿段任一帧超过此值 → 送回重审') 
    a = ap.parse_args()
    a.rooms = a.rooms if os.path.isabs(a.rooms) else os.path.join(BASE, a.rooms)
    a.out = a.out if os.path.isabs(a.out) else os.path.join(BASE, a.out)
    seg = importlib.import_module('segments_' + a.scorer)

    rooms = json.load(open(a.rooms, encoding='utf-8'))
    cand = [r for r in rooms if r.get('stream') and os.path.isdir(f'{FRAMES}/{r.get("web_rid")}')]
    print(f'candidates={len(cand)} th={a.th} hi={a.hi} mid={a.mid}', flush=True)
    with ThreadPoolExecutor(a.ff) as ex:
        out = [x for x in ex.map(work, [(r, seg) for r in cand]) if x]

    def frames_ge(x, k):
        return sum(1 for f in x['per_frame'] if f[k] >= a.th)

    hits = []
    review = []
    for x in out:
        sh, be, le = x['shoulder'], x['belly'], x['leg']
        fs, fb, fl = frames_ge(x, 'sh'), frames_ge(x, 'be'), frames_ge(x, 'le')
        one = max([(sh, 'sh', fs), (be, 'be', fb), (le, 'le', fl)], key=lambda t: t[0])
        condA = one[0] >= a.hi and one[2] >= 2
        two = [(v, k, n) for v, k, n in [(sh, 'sh', fs), (be, 'be', fb), (le, 'le', fl)]
               if v >= a.mid and n >= 2]
        condB = len(two) >= 2
        le_maxf = max((f['le'] for f in x['per_frame']), default=0)
        if a.leg_review and le_maxf > a.leg_review:
            x['needs_review'] = 'leg_over'
            x['leg_peak'] = round(le_maxf, 3)
            review.append(x)
            continue
        if not (condA or condB):
            continue
        x['tier'] = 'A' if condA else 'B'
        x['sustained'] = {'sh': fs, 'be': fb, 'le': fl}
        hits.append(x)
    hits.sort(key=lambda x: (-x['mx_frame'], -max(x['shoulder'], x['belly'], x['leg'])))
    allp = a.out.replace('.json', '_all.json')
    json.dump(out, open(allp, 'w', encoding='utf-8'), ensure_ascii=False)  # 全量分數供調閾值
    json.dump(hits, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    rp = a.out.replace('.json', '_review.json')
    json.dump(review, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'leg_review={len(review)} -> {rp}', flush=True)
    print(f'scored={len(out)} hits={len(hits)} -> {a.out}', flush=True)
    for k in ('sh', 'be', 'le'):
        print(f'  peak_{k}={sum(1 for x in out if max(f[k] for f in x["per_frame"]) >= a.th)}', flush=True)


if __name__ == '__main__':
    main()
