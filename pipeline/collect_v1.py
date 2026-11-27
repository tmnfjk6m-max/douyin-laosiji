#!/usr/bin/env python3
"""批量採集：分類頁 -> 房間清單 -> 逐房真實在線人數（v1）"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

IP = '43.109.134.18'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

def curl(url, out):
    r = subprocess.run(['curl', '-sS', '-m', '20', '--resolve', f'live.douyin.com:443:{IP}',
                        '-A', UA, '-H', 'Accept-Language: zh-CN,zh;q=0.9', '-o', out, '-w', '%{http_code}', url],
                       capture_output=True, text=True)
    return r.stdout.strip()

def stats_from(path):
    import parse_rooms_v3 as p
    txt = p.decode_flight(open(path, encoding='utf-8', errors='ignore').read())
    d = {}
    for k, pat, cast in [
        ('user_count_str', r'"user_count_str":"([^"]{1,12})"', str),
        ('display_long', r'"display_long":"([^"]{0,20})"', str),
        ('display_value', r'"display_value":(\d{1,12})', int),
        ('like_count', r'"like_count":(\d{1,12})', int),
        ('nickname', r'"nickname":"([^"]{1,24})"', str),
        ('status', r'"status":(\d{1,3})', int),
    ]:
        m = re.search(pat, txt)
        d[k] = cast(m.group(1)) if m else None
    return d

def main(cats, limit):
    import parse_rooms_v3 as p
    rooms, seen = [], set()
    for c in cats:
        f = f'/tmp/dycat_{c}.html'
        curl(f'https://live.douyin.com/category/{c}', f)
        try:
            for r in p.parse(f):
                if r['web_rid'] in seen: continue
                seen.add(r['web_rid']); r['category'] = c; rooms.append(r)
        except Exception as e:
            print('parse fail', c, e)
        print(f'cat {c} -> total {len(rooms)}', flush=True)
    rooms = rooms[:limit]
    def work(r):
        f = f'/tmp/dyr_{r["web_rid"]}.html'
        code = curl(f'https://live.douyin.com/{r["web_rid"]}', f)
        s = stats_from(f) if os.path.exists(f) else {}
        os.path.exists(f) and os.remove(f)
        s['http'] = code
        return {**r, **s}
    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(work, rooms))
    json.dump(rows, open('all_rooms.json', 'w'), ensure_ascii=False, indent=1)
    vals = sorted([r['display_value'] or 0 for r in rows], reverse=True)
    print('rows', len(rows), 'top vals', vals[:10])

if __name__ == '__main__':
    main([int(x) for x in sys.argv[1].split(',')], int(sys.argv[2]))
