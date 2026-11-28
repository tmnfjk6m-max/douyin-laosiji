#!/usr/bin/env python3
"""批量抽幀：rooms json（需含 stream）→ /tmp/scan/<web_rid>/*.jpg，3 幀、720 寬。

用法：python3 pipeline/grab_frames_v1.py --rooms run/kw_rooms_v1.json --cc 8
"""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

FRAMES = '/tmp/scan'


def grab(r):
    rid = str(r['web_rid'])
    d = os.path.join(FRAMES, rid)
    os.makedirs(d, exist_ok=True)
    have = [f for f in os.listdir(d) if f.endswith('.jpg')]
    if len(have) >= 3:
        return 1
    try:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', r['stream'],
                        '-vf', 'fps=1.5,scale=720:-2', '-frames:v', '3',
                        os.path.join(d, '%02d.jpg')],
                       capture_output=True, timeout=25)
    except Exception:
        pass
    return 1 if len([f for f in os.listdir(d) if f.endswith('.jpg')]) >= 2 else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rooms', required=True)
    ap.add_argument('--cc', type=int, default=8)
    a = ap.parse_args()
    rooms = json.load(open(a.rooms))
    ok = 0
    with ThreadPoolExecutor(max_workers=a.cc) as ex:
        for i, v in enumerate(ex.map(grab, rooms), 1):
            ok += v
            if i % 50 == 0:
                print('progress', i, 'ok', ok, flush=True)
    print('frames_ok', ok, '/', len(rooms))


if __name__ == '__main__':
    main()
