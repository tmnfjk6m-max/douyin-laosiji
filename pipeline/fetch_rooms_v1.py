#!/usr/bin/env python3
"""逐房間抓詳情頁，取真實在線人數（v1）"""
import json, re, subprocess, sys, os

IP = '43.109.134.18'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

def fetch(url, out):
    cmd = ['curl', '-sS', '-m', '20', '--resolve', f'live.douyin.com:443:{IP}',
           '-A', UA, '-H', 'Accept-Language: zh-CN,zh;q=0.9', '-o', out, '-w', '%{http_code}', url]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip()

def stats_from(html_path):
    import parse_rooms_v3 as p
    raw = open(html_path, encoding='utf-8', errors='ignore').read()
    txt = p.decode_flight(raw)
    out = {}
    m = re.search(r'"user_count_str":"([^"]{1,12})"', txt)
    out['user_count_str'] = m.group(1) if m else None
    m = re.search(r'"display_long":"([^"]{0,20})"', txt)
    out['display_long'] = m.group(1) if m else None
    m = re.search(r'"display_value":(\d{1,12})', txt)
    out['display_value'] = int(m.group(1)) if m else None
    m = re.search(r'"like_count":(\d{1,12})', txt)
    out['like_count'] = int(m.group(1)) if m else None
    return out

def main(src, out_path):
    rooms = json.load(open(src))['rooms']
    res = []
    for i, r in enumerate(rooms, 1):
        tmp = f'/tmp/dyroom_{r["web_rid"]}.html'
        code = fetch(f'https://live.douyin.com/{r["web_rid"]}', tmp)
        s = stats_from(tmp) if os.path.exists(tmp) else {}
        s['http'] = code
        s.update({'web_rid': r['web_rid'], 'nickname': r['nickname'], 'title': r['title'],
                  'cover': r['cover'], 'stream': r['stream']})
        res.append(s)
        print(f'[{i}/{len(rooms)}] {r["web_rid"]} {r["nickname"]} -> {s.get("display_long")} (http {code})', flush=True)
        os.path.exists(tmp) and os.remove(tmp)
    json.dump(res, open(out_path, 'w'), ensure_ascii=False, indent=1)
    print('saved', out_path, len(res))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
