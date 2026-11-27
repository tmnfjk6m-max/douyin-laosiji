#!/usr/bin/env python3
"""擴量採集 v1：目標 200 間不重複主播房（以 owner_id 去重）"""
import json, os, subprocess, sys

IP = '43.109.134.18'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

def curl(url, out):
    return subprocess.run(['curl','-sS','-m','20','--resolve',f'live.douyin.com:443:{IP}',
        '-A',UA,'-H','Accept-Language: zh-CN,zh;q=0.9','-o',out,'-w','%{http_code}',url],
        capture_output=True, text=True).stdout.strip()

def main(target):
    import parse_rooms_v3 as p
    seen, rooms, dup = set(), [], 0
    pages = 0
    for c in range(1, 40):
        if len(rooms) >= target: break
        f = f'/tmp/c200_{c}.html'
        code = curl(f'https://live.douyin.com/category/{c}', f)
        if code != '200': continue
        pages += 1
        try:
            rs = p.parse(f)
        except Exception:
            continue
        for r in rs:
            key = r.get('owner_id') or r['web_rid']
            if key in seen:
                dup += 1; continue
            seen.add(key); rooms.append(r)
            if len(rooms) >= target: break
        print(f'cat {c}: page_rooms={len(rs)} unique={len(rooms)} dup={dup}', flush=True)
    json.dump(rooms, open('rooms_200.json','w'), ensure_ascii=False, indent=1)
    print(f'DONE pages={pages} rooms={len(rooms)} dup_skipped={dup}')
    print('with stream', sum(1 for r in rooms if r.get('stream')),
          '| with owner_id', sum(1 for r in rooms if r.get('owner_id')))

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
