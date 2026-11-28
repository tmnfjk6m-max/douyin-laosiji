#!/usr/bin/env python3
"""關鍵字批抽幀：讀含 stream 的 json，每房 3 幀（fps=1.5, 720 寬），6 併發。

用法：python3 pipeline/kw_grab_v3.py --in run/kw_stream_v3.json --dir run/kw_frames3 --workers 6
"""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor


def grab(item):
    rid, r = item
    d = os.path.join(DIR, rid)
    os.makedirs(d, exist_ok=True)
    if len([f for f in os.listdir(d) if f.endswith('.jpg')]) >= 2:
        return 1
    try:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', r['stream'],
                        '-vf', 'fps=1.5,scale=720:-2', '-frames:v', '3',
                        os.path.join(d, '%02d.jpg')],
                       capture_output=True, timeout=25)
    except Exception:
        pass
    return 1 if len([f for f in os.listdir(d) if f.endswith('.jpg')]) >= 2 else 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--dir', default='run/kw_frames3')
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args()
    DIR = a.dir
    os.makedirs(DIR, exist_ok=True)

    data = json.load(open(a.inp))
    items = [(rid, r) for rid, r in data.items() if r.get('stream')]
    ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, v in enumerate(ex.map(grab, items), 1):
            ok += v
            if i % 20 == 0:
                print('%d/%d ok=%d' % (i, len(items), ok), flush=True)
    print('FRAMES ok', ok, '/', len(items))
