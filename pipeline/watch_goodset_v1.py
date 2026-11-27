#!/usr/bin/env python3
"""Y：17 間 goodset 復播偵測 → 抽幀 → v2/v15 雙評分 → 追加紀錄。

只記錄、不改 rooms.js（除非加 --write）。
用法：python3 watch_goodset_v1.py [--start 1] [--end 107] [--write] [--ff 6]
"""
import argparse, json, os, statistics as st, subprocess, sys, time
import datetime as dt
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
BASE = os.getcwd()
os.chdir(SITE)
sys.path.insert(0, HERE)
import parse_rooms_v3 as P  # noqa: E402
import segments_v2 as V2  # noqa: E402
import segments_v15 as V15  # noqa: E402

IP = '43.109.134.18'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
TMP = '/tmp/goodset'
ANN = '/tmp/goodset_ann'
LOG = 'run/goodset_log_v1.jsonl'


def goodset():
    p = os.path.join(SITE, 'data', 'rooms.js')
    rows = json.loads(open(p, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
    return {str(r['rid']): r for r in rows}


def fetch(c):
    os.makedirs('/tmp/goodset_cat', exist_ok=True)
    f = f'/tmp/goodset_cat/c{c}.html'
    try:
        code = subprocess.run(['curl', '-sS', '-m', '15', '--resolve', f'live.douyin.com:443:{IP}',
                               '-A', UA, '-o', f, '-w', '%{http_code}',
                               f'https://live.douyin.com/category/{c}'],
                              capture_output=True, text=True, timeout=25).stdout.strip()
        if code != '200':
            return []
        return P.parse(f)
    except Exception:
        return []


def grab(r):
    rid = str(r['web_rid'])
    d = f'{TMP}/{rid}'
    os.makedirs(d, exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', r['stream'],
                    '-vf', 'fps=1.5,scale=720:-2', '-frames:v', '3', f'{d}/{dt.datetime.now():%H%M%S}_%02d.jpg'],
                   timeout=20, capture_output=True)
    return rid, len([f for f in os.listdir(d) if f.endswith('.jpg')])


def agg(mod, d, rid):
    vals = {'shoulder': [], 'belly': [], 'leg': []}
    last = None
    fs = sorted([f for f in os.listdir(d) if f.endswith('.jpg')])[-3:]
    for f in fs:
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
    o['t1'] = round(0.4 * last.get('frame_ok', 0) + 0.35 * last.get('front', 0) + 0.25 * last.get('light', 0), 3)
    o['mx'] = max(o['shoulder'], o['belly'], o['leg'])
    o['pass'] = min(o['shoulder'], o['belly'], o['leg']) > 0
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=107)
    ap.add_argument('--ff', type=int, default=6)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()

    gs = goodset()
    print(f'goodset={len(gs)} scanning cats {a.start}-{a.end}', flush=True)
    hits = {}
    for c in range(a.start, a.end + 1):
        for r in fetch(c):
            rid = str(r.get('web_rid'))
            if rid in gs and r.get('stream') and rid not in hits:
                hits[rid] = r
        if c % 20 == 0:
            time.sleep(0.3)
    print(f'live_hits={len(hits)}/{len(gs)}', flush=True)
    if not hits:
        open(LOG, 'a', encoding='utf-8').write(json.dumps(
            {'ts': dt.datetime.now().isoformat(timespec='seconds'), 'hits': 0}, ensure_ascii=False) + '\n')
        print('DONE no live room', flush=True)
        return

    os.makedirs(TMP, exist_ok=True)
    with ThreadPoolExecutor(a.ff) as ex:
        got = list(ex.map(grab, list(hits.values())))

    recs = []
    for (rid, n), r in zip(got, list(hits.values())):
        if n < 2:
            recs.append({'ts': dt.datetime.now().isoformat(timespec='seconds'), 'rid': rid,
                         'name': gs[rid].get('name'), 'state': 'frames_fail', 'frames': n})
            continue
        d = f'{TMP}/{rid}'
        x2 = agg(V2, d, rid)
        x15 = agg(V15, d, rid)
        if not x2 or not x15:
            recs.append({'ts': dt.datetime.now().isoformat(timespec='seconds'), 'rid': rid,
                         'name': gs[rid].get('name'), 'state': 'score_fail'})
            continue
        rec = {'ts': dt.datetime.now().isoformat(timespec='seconds'), 'rid': rid,
               'name': gs[rid].get('name'), 'state': 'ok',
               'old': {k: gs[rid].get(k) for k in ('sh', 'be', 'le', 'mx')},
               'v2': x2, 'v15': x15,
               'delta_mx': round(x15['mx'] - (gs[rid].get('mx') or 0), 3)}
        recs.append(rec)
        print(f"  {rid} {gs[rid].get('name')} old_mx={gs[rid].get('mx')} "
              f"v2={x2['mx']} v15={x15['mx']} pass15={x15['pass']}", flush=True)

    with open(LOG, 'a', encoding='utf-8') as f:
        for x in recs:
            f.write(json.dumps(x, ensure_ascii=False) + '\n')
    json.dump(recs, open('run/goodset_last_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    if a.write:
        upd = {}
        for x in recs:
            if x['state'] == 'ok' and x['v15']['pass'] and x['v15']['mx'] >= (gs[x['rid']].get('mx') or 0):
                upd[x['rid']] = x['v15']
        if upd:
            p = os.path.join(SITE, 'data', 'rooms.js')
            rows = json.loads(open(p, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
            for r in rows:
                u = upd.get(str(r['rid']))
                if u:
                    r.update({'sh': u['shoulder'], 'be': u['belly'], 'le': u['leg'], 'mx': u['mx'], 't1': u['t1'], 'v': 15})
            open(p + '.bak', 'w', encoding='utf-8').write(open(p, encoding='utf-8').read())
            open(p, 'w', encoding='utf-8').write('window.ROOMS = ' + json.dumps(rows, ensure_ascii=False) + ';\n')
            print(f'rooms.js updated {len(upd)} rooms', flush=True)
    print(f'DONE recs={len(recs)}', flush=True)


if __name__ == '__main__':
    main()
