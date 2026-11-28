#!/usr/bin/env python3
"""關鍵字池 -> 抓 stream：對 pool_kw_v2.json 的房逐間抓直播頁並解析 stream。

用法：python3 pipeline/kw_stream_v1.py --in run/pool_kw_v2.json --out run/kw_stream_v1.json --per 30 --workers 6
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse_rooms_v3 as p

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
TMP = '/tmp/kwstream'


def fetch(rid):
    os.makedirs(TMP, exist_ok=True)
    f = os.path.join(TMP, '%s.html' % rid)
    try:
        subprocess.run(['curl', '-sS', '-m', '15', '-A', UA,
                        '-H', 'Accept-Language: zh-CN,zh;q=0.9',
                        '-o', f, '-w', '%{http_code}',
                        'https://live.douyin.com/%s' % rid],
                       capture_output=True, text=True, timeout=20)
        rows = p.parse(f) or []
    except Exception:
        return None
    for r in rows:
        if str(r.get('web_rid')) == str(rid):
            return r
    return rows[0] if rows else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--per', type=int, default=30)
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--outdir', default='run/kw_frames')
    a = ap.parse_args()

    d = json.load(open(a.inp))
    buckets = d.get('buckets', {})
    picked = {}
    for k, v in buckets.items():
        n = 0
        for x in v:
            rid = str(x['web_rid'])
            if rid in picked:
                n += 1
                continue
            if n >= a.per:
                break
            picked[rid] = {'bucket': k, 'title': x.get('title'), 'is_new': x.get('is_new')}
            n += 1
    print('picked', len(picked), flush=True)

    ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, (rid, r) in enumerate(zip(list(picked), ex.map(fetch, list(picked))), 1):
            if r and r.get('stream'):
                picked[rid]['stream'] = r['stream']
                picked[rid]['nickname'] = r.get('nickname')
                ok += 1
            if i % 20 == 0:
                print('%d/%d stream_ok=%d' % (i, len(picked), ok), flush=True)
    json.dump(picked, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', a.out, 'stream_ok', ok, '/', len(picked))


if __name__ == '__main__':
    main()
