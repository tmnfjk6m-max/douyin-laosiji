#!/usr/bin/env python3
"""批量抽幀 v1：200 房 × 3 幀，6 併發"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

def grab(r):
    d = f'frames4/{r["web_rid"]}'
    os.makedirs(d, exist_ok=True)
    if len([f for f in os.listdir(d) if f.endswith('.jpg')]) >= 2: return 1
    try:
        subprocess.run(['ffmpeg','-y','-loglevel','error','-i',r['stream'],
                        '-vf','fps=1.5,scale=720:-2','-frames:v','3',f'{d}/%02d.jpg'],
                       capture_output=True, timeout=18)
    except Exception:
        pass
    return 1 if len([f for f in os.listdir(d) if f.endswith('.jpg')]) >= 2 else 0

def main():
    rooms = json.load(open('rooms_200.json'))
    os.makedirs('frames4', exist_ok=True)
    ok = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, v in enumerate(ex.map(grab, rooms), 1):
            ok += v
            if i % 20 == 0: print(f'{i}/200 ok={ok}', flush=True)
    print('FINAL frames ok rooms', ok, '/', len(rooms), flush=True)

if __name__ == '__main__':
    main()
