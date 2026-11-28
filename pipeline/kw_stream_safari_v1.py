#!/usr/bin/env python3
"""Safari 抓 stream（curl 會被驗證碼中間頁攔，走真瀏覽器）：

逐房 SPA 導航 live.douyin.com/<rid>，從 HTML 的 stream_url 段抽 flv/m3u8 拉流地址。

用法：python3 pipeline/kw_stream_safari_v1.py --in run/kw_stream_v1.json --out run/kw_stream_v2.json --wait 7
"""
import argparse
import json
import re
import subprocess
import time


def js(expr):
    scr = ('tell application "Safari"\n do JavaScript "%s" in front document\nend tell'
           % expr.replace('\\', '\\\\').replace('"', '\\"'))
    r = subprocess.run(['osascript', '-e', scr], capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def go(url):
    subprocess.run(['osascript', '-e',
                    'tell application "Safari" to set URL of front document to "%s"' % url])


SLICE = ("(()=>{var h=document.documentElement.innerHTML;var i=h.indexOf('stream_url');"
         "return i<0?'NONE':h.slice(i,i+1200)})()")

URL_RE = re.compile(r'http://[^\\]+\.flv')


def fix_url(raw):
    """把 \\u0026 還原成 &，再截到反斜線前的完整簽名 URL。"""
    s = (raw or '').replace('\\u0026', '&')
    m = URL_RE.search(s)
    return m.group(0) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--wait', type=float, default=7)
    a = ap.parse_args()

    data = json.load(open(a.inp))
    rids = list(data)
    found = 0
    for i, rid in enumerate(rids, 1):
        cur = data[rid].get('stream') or ''
        if cur and 'wsSecret' in cur:
            found += 1
            continue
        go('https://live.douyin.com/%s' % rid)
        time.sleep(a.wait)
        u = fix_url(js(SLICE))
        if u and 'wsSecret' in u:
            data[rid]['stream'] = u
            data[rid].pop('offline', None)
            found += 1
        else:
            data[rid]['stream'] = ''
            data[rid]['offline'] = True
        if i % 10 == 0:
            print('%d/%d stream=%d' % (i, len(rids), found), flush=True)
        if i % 20 == 0:
            json.dump(data, open(a.out, 'w'), ensure_ascii=False, indent=1)

    json.dump(data, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print('OUT', a.out, 'stream', found, '/', len(rids))


if __name__ == '__main__':
    main()
