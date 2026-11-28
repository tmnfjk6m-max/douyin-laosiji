#!/usr/bin/env python3
"""擴池 v2：直連 live.douyin.com/category/<c> 抓分類頁（輪替池），支援關鍵字標記。

用法：python3 pipeline/pool_expand_v2.py --start 1 --end 250 --out run/cat_v2.json
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse_rooms_v3 as p

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
TMP = '/tmp/catv2'

KW = ['舞蹈', '舞', '颜值', '顏值', '颜', '写真', '寫真', '菜单', '菜單', '体力', '體力', '健身', '瑜伽', '燃脂', '普拉提', '跳操']


def fetch(c):
    os.makedirs(TMP, exist_ok=True)
    f = os.path.join(TMP, 'c%d.html' % c)
    code = subprocess.run(['curl', '-sS', '-m', '15', '-A', UA,
                           '-H', 'Accept-Language: zh-CN,zh;q=0.9',
                           '-H', 'Referer: https://live.douyin.com/',
                           '-o', f, '-w', '%{http_code}',
                           'https://live.douyin.com/category/%d?rn=%d' % (c, int(time.time() * 1000) % 9999)],
                          capture_output=True, text=True).stdout.strip()
    if code != '200':
        return []
    try:
        return p.parse(f) or []
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=250)
    ap.add_argument('--out', required=True)
    ap.add_argument('--gap', type=float, default=0.4)
    a = ap.parse_args()

    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rooms = {}
    if os.path.exists(out):
        for r in json.load(open(out, encoding='utf-8')):
            if r.get('owner_id'):
                rooms[r['owner_id']] = r

    empty = 0
    for c in range(a.start, a.end + 1):
        rs = fetch(c)
        if not rs:
            empty += 1
        for r in rs:
            oid = r.get('owner_id')
            if not oid:
                continue
            t = (r.get('title') or '') + ' ' + (r.get('nickname') or '')
            tags = [k for k in KW if k in t]
            r['kw_tags'] = tags
            if oid not in rooms:
                rooms[oid] = r
            elif tags and not rooms[oid].get('kw_tags'):
                rooms[oid]['kw_tags'] = tags
        if c % 20 == 0:
            json.dump(list(rooms.values()), open(out, 'w', encoding='utf-8'), ensure_ascii=False)
            hit = sum(1 for r in rooms.values() if r.get('kw_tags'))
            print('c=%d rooms=%d kw_hit=%d empty=%d' % (c, len(rooms), hit, empty), flush=True)
        time.sleep(a.gap)

    json.dump(list(rooms.values()), open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    hit = [r for r in rooms.values() if r.get('kw_tags')]
    print('DONE rooms=%d kw_hit=%d stream=%d' % (
        len(rooms), len(hit), sum(1 for r in rooms.values() if r.get('stream'))), flush=True)


if __name__ == '__main__':
    main()
