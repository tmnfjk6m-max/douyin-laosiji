#!/usr/bin/env python3
"""關鍵字直播池採樣：用本機 Safari（已登入抖音）開 www.douyin.com/search/<kw>?type=live，
點「直播」分頁、滾動載入，抽取 live.douyin.com/<web_rid> 與暱稱。

用法：python3 pipeline/kw_search_v1.py --kws 舞蹈,颜值 --out run/kw_1.json --scrolls 8
"""
import argparse
import json
import os
import subprocess
import time
import urllib.parse

EXTRACT = (
    "(()=>{var e=[...document.querySelectorAll('[data-e2e=\"user-info-living\"]')];"
    "var o=[];e.forEach(x=>{var a=x.closest('a');if(!a)return;var h=String(a.getAttribute('href')||'');"
    "var i=h.indexOf('live.douyin.com/');if(i<0)return;var r=h.slice(i+16).split('?')[0];"
    "if(r.length>=8&&!isNaN(Number(r))){"
    "o.push(r+'~'+String(a.textContent||'').slice(0,40))}});"
    "return o.join(' @@ ')})()"
)


def js(expr):
    scr = ('tell application "Safari"\n do JavaScript "%s" in front document\nend tell'
           % expr.replace('\\', '\\\\').replace('"', '\\"'))
    r = subprocess.run(['osascript', '-e', scr], capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def click_live_tab():
    js("(()=>{var t=[...document.querySelectorAll('div,span,a')].find(e=>e.children.length===0"
       "&&(e.innerText||'').trim()==='直播'&&e.closest('[class*=tab]'));if(t)t.click();return 'x'})()")


def harvest(kw, scrolls):
    url = 'https://www.douyin.com/search/%s?type=live' % urllib.parse.quote(kw)
    subprocess.run(['osascript', '-e', 'tell application "Safari" to set URL of front document to "%s"' % url])
    time.sleep(8)
    click_live_tab()
    time.sleep(4)
    seen = {}
    for _ in range(scrolls):
        raw = js(EXTRACT)
        for part in raw.split(' @@ '):
            if '~' in part:
                rid, t = part.split('~', 1)
                seen.setdefault(rid, t.strip())
        js("scrollBy(0,1400);'x'")
        time.sleep(2.4)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kws', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--scrolls', type=int, default=8)
    args = ap.parse_args()

    data = {}
    for kw in [k.strip() for k in args.kws.split(',') if k.strip()]:
        rooms = harvest(kw, args.scrolls)
        data[kw] = rooms
        print(kw, len(rooms), list(rooms.items())[:2], flush=True)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(data, open(args.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', args.out, 'total', len({r for v in data.values() for r in v}))


if __name__ == '__main__':
    main()
