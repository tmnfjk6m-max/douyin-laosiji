#!/usr/bin/env python3
"""掃描 live.douyin.com/category/{id} 取房間資料（id=owner_id 去重）。

用法：python3 collect_cat_v1.py --start 1 --end 200 --out run/cat_1_200.json
可斷點續跑：已存在的 out 會沿用既有資料。
"""
import argparse, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.abspath(os.path.join(HERE, '..', '..', 'douyin-live-test'))
sys.path.insert(0, WORK)
import parse_rooms_v3 as p  # noqa: E402

IP = '43.109.134.18'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
TMP = '/tmp/collectcat'


def fetch(c):
    os.makedirs(TMP, exist_ok=True)
    f = f'{TMP}/c{c}.html'
    code = subprocess.run(['curl', '-sS', '-m', '15', '--resolve', f'live.douyin.com:443:{IP}',
                           '-A', UA, '-o', f, '-w', '%{http_code}',
                           f'https://live.douyin.com/category/{c}'], capture_output=True, text=True).stdout.strip()
    if code != '200':
        return None
    try:
        return p.parse(f)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=200)
    ap.add_argument('--out', required=True)
    ap.add_argument('--gap', type=float, default=0.8)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rooms = {}
    if os.path.exists(out):
        for r in json.load(open(out, encoding='utf-8')):
            rooms[r['owner_id']] = r
    cards = 0
    for c in range(a.start, a.end + 1):
        rs = fetch(c)
        if rs:
            cards += len(rs)
            for r in rs:
                if r.get('owner_id') and r['owner_id'] not in rooms:
                    rooms[r['owner_id']] = r
        if c % 10 == 0:
            json.dump(list(rooms.values()), open(out, 'w', encoding='utf-8'), ensure_ascii=False)
            print(f'c={c} cards={cards} unique={len(rooms)}', flush=True)
        time.sleep(a.gap)
    json.dump(list(rooms.values()), open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'DONE cards={cards} unique={len(rooms)} -> {out}', flush=True)


if __name__ == '__main__':
    main()
