#!/usr/bin/env python3
"""關鍵字直播搜尋採樣（Safari 已登入）：www.douyin.com/search/<kw> → 點結果列「直播」分頁 →
滾動載入 → 抽所有 a[href*='live.douyin.com'] 的 web_rid。單頁實測可達 60+ 間。

用法：python3 pipeline/kw_search_v2.py --kws 舞蹈,颜值 --out run/kw_s2_a.json --rounds 3 --scrolls 6
"""
import argparse
import json
import os
import subprocess
import time
import urllib.parse

EXTRACT = (
    "(()=>{var e=[...document.querySelectorAll('a[href*=\"live.douyin.com\"]')];var o=[];"
    "e.forEach(a=>{var h=String(a.href||'');var i=h.indexOf('live.douyin.com/');if(i<0)return;"
    "var r=h.slice(i+16).split('?')[0];"
    "if(r.length>=8&&!isNaN(Number(r)))o.push(r+'~'+String(a.textContent||'').slice(0,32))});"
    "return o.join(' @@ ')})()"
)

CLICK_TAB = ("(()=>{var n=[...document.querySelectorAll('div,span,a')].filter(e=>e.children.length===0"
             "&&(e.innerText||'').trim()==='直播');if(!n.length)return 'no';n[n.length-1].click();return 'ok'})()")


def js(expr):
    scr = ('tell application "Safari"\n do JavaScript "%s" in front document\nend tell'
           % expr.replace('\\', '\\\\').replace('"', '\\"'))
    r = subprocess.run(['osascript', '-e', scr], capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def harvest(kw, rounds, scrolls):
    seen = {}
    for rd in range(rounds):
        url = 'https://www.douyin.com/search/%s' % urllib.parse.quote(kw)
        subprocess.run(['osascript', '-e',
                        'tell application "Safari" to set URL of front document to "%s"' % url])
        time.sleep(10)
        js(CLICK_TAB)
        time.sleep(5)
        for _ in range(scrolls):
            raw = js(EXTRACT)
            for p in raw.split(' @@ '):
                if '~' in p:
                    rid, t = p.split('~', 1)
                    seen.setdefault(rid, t.strip())
            js("scrollBy(0,1400);'x'")
            time.sleep(2.4)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kws', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--scrolls', type=int, default=6)
    a = ap.parse_args()

    data = {}
    for kw in [k.strip() for k in a.kws.split(',') if k.strip()]:
        rooms = harvest(kw, a.rounds, a.scrolls)
        data[kw] = rooms
        print(kw, len(rooms), flush=True)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(data, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', a.out, 'unique', len({r for v in data.values() for r in v}))


if __name__ == '__main__':
    main()
