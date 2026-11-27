#!/usr/bin/env python3
"""X：同一批幀雙評分（v2 vs v15），出逐間對照表。

用法：
  python3 rescore_v1.py [--rooms pipeline/run/rescore_cat_v1.json] \
      [--out run/rescore_v1.json] [--md docs/rescore_report_v1.md] \
      [--ff 8] [--sc 4] [--limit 0] [--grab-timeout 20]
"""
import argparse, json, os, statistics as st, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
BASE = os.getcwd()
os.chdir(SITE)
sys.path.insert(0, HERE)
import segments_v2 as V2  # noqa: E402
import segments_v15 as V15  # noqa: E402

TMP = '/tmp/rescore'
ANN = '/tmp/rescore_ann'
GRAB_T = 20


def grab(r):
    rid = str(r['web_rid'])
    d = f'{TMP}/{rid}'
    os.makedirs(d, exist_ok=True)
    fs = [f for f in os.listdir(d) if f.endswith('.jpg')] if os.path.isdir(d) else []
    if len(fs) < 2:
        try:
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', r['stream'],
                            '-vf', 'fps=1.5,scale=720:-2', '-frames:v', '3', f'{d}/%02d.jpg'],
                           timeout=GRAB_T, capture_output=True)
        except Exception:
            pass
    n = len([f for f in os.listdir(d) if f.endswith('.jpg')]) if os.path.isdir(d) else 0
    return rid, n


def agg(mod, d, rid):
    vals = {'shoulder': [], 'belly': [], 'leg': []}
    last = None
    for f in sorted(os.listdir(d))[:3]:
        if not f.endswith('.jpg'):
            continue
        rr = mod.analyze(f'{d}/{f}', f'{ANN}/{rid}/{mod.__name__}', rid)
        if not rr or not rr.get('ok'):
            continue
        last = rr
        for k in vals:
            if isinstance(rr.get(k), (int, float)):
                vals[k].append(rr[k])
    if last is None:
        return None
    o = {}
    for k, vv in vals.items():
        o[k] = round(st.median(vv), 3) if vv else 0
        o[k + '_max'] = round(max(vv), 3) if vv else 0
    o['t1'] = round(0.4 * last.get('frame_ok', 0) + 0.35 * last.get('front', 0) + 0.25 * last.get('light', 0), 3)
    o['mx'] = max(o['shoulder'], o['belly'], o['leg'])
    o['pass'] = min(o['shoulder_max'], o['belly_max'], o['leg_max']) > 0
    return o


def score(item):
    r, rid, n = item
    if n < 2:
        return None
    d = f'{TMP}/{rid}'
    a = agg(V2, d, rid)
    b = agg(V15, d, rid)
    if a is None or b is None:
        return None
    return {'rid': rid, 'name': r.get('nickname'), 'title': (r.get('title') or '')[:28],
            'head': r.get('user_count_str'), 'v2': a, 'v15': b}


def build_md(rows, n_cand, n_frames, n_score, rooms_js):
    r2p = sum(1 for x in rows if x['v2']['pass'])
    r15p = sum(1 for x in rows if x['v15']['pass'])
    both = sum(1 for x in rows if x['v2']['pass'] and x['v15']['pass'])
    only15 = sum(1 for x in rows if x['v15']['pass'] and not x['v2']['pass'])
    only2 = sum(1 for x in rows if x['v2']['pass'] and not x['v15']['pass'])
    d = [x['v15']['mx'] - x['v2']['mx'] for x in rows]
    L = []
    L.append('# v2 / v15 雙評分對照 v1（980 間在播池）\n')
    L.append(f'- 候選（有 stream）：{n_cand}｜抽幀成功（≥2 幀）：{n_frames}｜雙評分成功：{n_score}')
    L.append(f'- v2 合格：{r2p}｜v15 合格：{r15p}｜交集：{both}｜僅 v15 放行：{only15}｜僅 v2 放行：{only2}')
    if d:
        L.append(f'- mx 差值（v15 - v2）：中位 {st.median(d):+.3f}｜均值 {sum(d)/len(d):+.3f}｜'
                 f'最大回撤 {min(d):+.3f}｜最大上修 {max(d):+.3f}')
    L.append('\n## Top 20（按 v15 mx 排序）\n')
    L.append('| # | 房間 | 在線 | v15 mx | v2 mx | Δ | v15(sh/be/le) | v2(sh/be/le) |')
    L.append('|---|------|------|--------|-------|---|---------------|--------------|')
    for i, x in enumerate(sorted(rows, key=lambda z: -z['v15']['mx'])[:20], 1):
        a, b = x['v2'], x['v15']
        L.append(f"| {i} | {x['name']} | {x['head'] or ''} | {b['mx']:.3f} | {a['mx']:.3f} | "
                 f"{b['mx']-a['mx']:+.3f} | {b['shoulder']:.2f}/{b['belly']:.2f}/{b['leg']:.2f} | "
                 f"{a['shoulder']:.2f}/{a['belly']:.2f}/{a['leg']:.2f} |")
    L.append('\n## 差異最大的 10 間\n')
    L.append('| 房間 | v2 mx | v15 mx | Δ | 判定變化 |')
    L.append('|------|-------|--------|---|----------|')
    for x in sorted(rows, key=lambda z: -abs(z['v15']['mx'] - z['v2']['mx']))[:10]:
        a, b = x['v2'], x['v15']
        ch = ('v2✗→v15✓' if b['pass'] and not a['pass'] else
              'v2✓→v15✗' if a['pass'] and not b['pass'] else '不變')
        L.append(f"| {x['name']} | {a['mx']:.3f} | {b['mx']:.3f} | {b['mx']-a['mx']:+.3f} | {ch} |")
    if rooms_js:
        L.append('\n## 17 間 goodset 舊分數（v2 尺度，供交叉比對）\n')
        L.append('| 房間 | v2 mx | sh | be | le |')
        L.append('|------|-------|----|----|----|')
        for r in rooms_js:
            L.append(f"| {r.get('name')} | {r.get('mx', 0):.3f} | {r.get('sh', 0):.2f} | "
                     f"{r.get('be', 0):.2f} | {r.get('le', 0):.2f} |")
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rooms', default='pipeline/run/rescore_cat_v1.json')
    ap.add_argument('--out', default='run/rescore_v1.json')
    ap.add_argument('--md', default='docs/rescore_report_v1.md')
    ap.add_argument('--ff', type=int, default=8)
    ap.add_argument('--sc', type=int, default=4)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--grab-timeout', type=int, default=20)
    a = ap.parse_args()
    global GRAB_T
    GRAB_T = a.grab_timeout

    def ap_path(p):
        return p if os.path.isabs(p) else os.path.join(BASE, p)

    rooms = [r for r in json.load(open(ap_path(a.rooms), encoding='utf-8'))
             if r.get('stream') and r.get('web_rid')]
    if a.limit:
        rooms = rooms[:a.limit]
    print(f'candidates={len(rooms)}', flush=True)
    os.makedirs(TMP, exist_ok=True)

    with ThreadPoolExecutor(a.ff) as ex:
        got = list(ex.map(grab, rooms))
    ok = [(rooms[i], rid, n) for i, (rid, n) in enumerate(got) if n >= 2]
    print(f'frames_ok={len(ok)}', flush=True)

    rows = []
    with ThreadPoolExecutor(a.sc) as ex:
        for x in ex.map(score, ok):
            if x:
                rows.append(x)
    rows.sort(key=lambda z: -z['v15']['mx'])

    rooms_js = None
    p = os.path.join(SITE, 'data', 'rooms.js')
    if os.path.exists(p):
        rooms_js = json.loads(open(p, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))

    json.dump(rows, open(ap_path(a.out), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    md = build_md(rows, len(rooms), len(ok), len(rows), rooms_js)
    os.makedirs(os.path.dirname(ap_path(a.md)), exist_ok=True)
    open(ap_path(a.md), 'w', encoding='utf-8').write(md)
    print(f'DONE scored={len(rows)} -> {a.out} / {a.md}', flush=True)


if __name__ == '__main__':
    main()
