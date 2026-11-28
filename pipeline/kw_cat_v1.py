#!/usr/bin/env python3
"""分類直播池深挖（Safari 已登入抖音）：開啟 live.douyin.com/categorynew/<part>，
無限滾動載入卡片，抽 livecard-title 的 web_rid 與標題。

用法：python3 pipeline/kw_cat_v1.py --parts 4_105,4_107,4_108 --out run/kw_cat_1.json --scrolls 26
"""
import argparse
import json
import os
import subprocess
import time

EXTRACT = (
    "(()=>{var t=[...document.querySelectorAll('[data-e2e=\"livecard-title\"]')];var o=[];"
    "t.forEach(x=>{var a=x.closest('a');if(!a)return;var h=String(a.getAttribute('href')||'');"
    "var i=h.indexOf('live.douyin.com/');if(i<0)return;var r=h.slice(i+16).split('?')[0];"
    "if(r.length>=8&&!isNaN(Number(r)))o.push(r+'~'+String(x.textContent||'').slice(0,40))});"
    "return o.join(' @@ ')})()"
)


def js(expr):
    scr = ('tell application "Safari"\n do JavaScript "%s" in front document\nend tell'
           % expr.replace('\\', '\\\\').replace('"', '\\"'))
    r = subprocess.run(['osascript', '-e', scr], capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def harvest(part, scrolls, rounds=1):
    seen = {}
    for rd in range(rounds):
        url = 'https://live.douyin.com/categorynew/%s?rn=%d' % (part, 1000 + rd * 7 + int(time.time()) % 97)
        subprocess.run(['osascript', '-e',
                        'tell application "Safari" to set URL of front document to "%s"' % url])
        time.sleep(8)
        stagnant = 0
        for _ in range(scrolls):
            raw = js(EXTRACT)
            before = len(seen)
            for p in raw.split(' @@ '):
                if '~' in p:
                    rid, title = p.split('~', 1)
                    seen.setdefault(rid, title.strip())
            stagnant = stagnant + 1 if len(seen) == before else 0
            if stagnant >= 6:
                break
            js("scrollBy(0,1600);'x'")
            time.sleep(2.2)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parts', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--scrolls', type=int, default=26)
    ap.add_argument('--rounds', type=int, default=1)
    a = ap.parse_args()

    data = {}
    for part in [p.strip() for p in a.parts.split(',') if p.strip()]:
        rooms = harvest(part, a.scrolls, a.rounds)
        data[part] = rooms
        print(part, len(rooms), list(rooms.items())[:2], flush=True)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(data, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', a.out, 'unique', len({r for v in data.values() for r in v}))


if __name__ == '__main__':
    main()
