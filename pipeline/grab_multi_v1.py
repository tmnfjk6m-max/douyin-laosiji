#!/usr/bin/env python3
"""多幀抓取 v1：每個房間連抽 5 幀（相隔 0.5s），用於投票"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

IP = '43.109.134.18'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

def curl(url, out):
    return subprocess.run(['curl','-sS','-m','20','--resolve',f'live.douyin.com:443:{IP}',
        '-A',UA,'-H','Accept-Language: zh-CN,zh;q=0.9','-o',out,'-w','%{http_code}',url],
        capture_output=True, text=True).stdout.strip()

def grab(r):
    d = f'frames3/{r["web_rid"]}'
    os.makedirs(d, exist_ok=True)
    if len(os.listdir(d)) >= 4: return r
    try:
        subprocess.run(['ffmpeg','-y','-loglevel','error','-i',r['stream'],
                        '-vf','fps=2,scale=720:-2','-frames:v','5',f'{d}/%02d.jpg'],
                       capture_output=True, timeout=20)
    except Exception:
        return None
    return r if len(os.listdir(d)) >= 3 else None

def main(cats, limit):
    import parse_rooms_v3 as p
    os.makedirs('frames3', exist_ok=True)
    rooms = []
    for c in cats:
        f = f'/tmp/mcat_{c}.html'
        curl(f'https://live.douyin.com/category/{c}', f)
        rooms += [r for r in p.parse(f) if r.get('stream')]
    rooms = rooms[:limit]
    ok = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for x in ex.map(grab, rooms):
            if x: ok.append(x)
    json.dump(ok, open('rooms_multi.json','w'), ensure_ascii=False, indent=1)
    print('rooms ok', len(ok), '/', len(rooms))

if __name__ == '__main__':
    main([int(x) for x in sys.argv[1].split(',')], int(sys.argv[2]))
