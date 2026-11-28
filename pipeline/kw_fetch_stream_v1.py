#!/usr/bin/env python3
"""為關鍵字池補 stream：逐間抓 live.douyin.com/<rid> 頁面，parse 出 title/nickname/stream。

用法：python3 pipeline/kw_fetch_stream_v1.py --pool run/pool_kw_v2.json --out run/kw_rooms_v1.json --cc 8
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
import parse_rooms_v3 as P

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
TMP = '/tmp/kwres'
LOCK = __import__('threading').Lock()
OUT = {}


def fetch(rid):
    os.makedirs(TMP, exist_ok=True)
    f = os.path.join(TMP, rid + '.html')
    code = subprocess.run(['curl', '-sS', '-m', '18', '-A', UA,
                           '-H', 'Accept-Language: zh-CN,zh;q=0.9',
                           '-H', 'Referer: https://live.douyin.com/',
                           '-o', f, '-w', '%{http_code}',
                           'https://live.douyin.com/' + rid],
                          capture_output=True, text=True).stdout.strip()
    room = None
    if code == '200' and os.path.exists(f):
        try:
            rs = P.parse(f)
            if rs:
                r = rs[0] if isinstance(rs, list) else rs
                room = {'web_rid': rid, 'title': r.get('title'),
                        'nickname': r.get('nickname'), 'stream': r.get('stream'),
                        'cat': r.get('cat')}
        except Exception:
            room = None
    with LOCK:
        if room and room.get('stream'):
            OUT[rid] = room
    return 1 if (room and room.get('stream')) else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pool', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--cc', type=int, default=8)
    a = ap.parse_args()

    pool = json.load(open(a.pool))
    buckets = pool['buckets']
    tag = {}
    for k, v in buckets.items():
        for x in v:
            tag.setdefault(x['web_rid'], set()).add(k)
    rids = list(tag)
    print('rooms', len(rids), flush=True)

    ok = 0
    with ThreadPoolExecutor(max_workers=a.cc) as ex:
        for i, r in enumerate(ex.map(fetch, rids), 1):
            ok += r
            if i % 50 == 0:
                print('progress', i, 'ok', ok, flush=True)
            time.sleep(0.03)

    data = []
    for rid, r in OUT.items():
        r['buckets'] = sorted(tag.get(rid, []))
        data.append(r)
    json.dump(data, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', a.out, 'with_stream', len(data))


if __name__ == '__main__':
    main()
