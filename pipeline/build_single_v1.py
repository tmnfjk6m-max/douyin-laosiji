#!/usr/bin/env python3
"""把 template_solo.html + data/rooms.js + data/focus.js + 缩图，打包成单文件 index.html。

用途：手机（豆包预览、微信、直接双击）打开外部 js/图 会全部失效，
只有单文件内嵌 data URI 才能在手机上正常显示。

用法：
    python3 pipeline/build_single_v1.py
"""
import base64, io, json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, 'template_solo.html')
ROOMS = os.path.join(ROOT, 'data', 'rooms.js')
FOCUS = os.path.join(ROOT, 'data', 'focus.js')
OUT = os.path.join(ROOT, 'index.html')

WIDTH, QUALITY = 360, 64


def load_js(path):
    raw = open(path, encoding='utf-8').read()
    return json.loads(raw.split('=', 1)[1].strip().rstrip(';'))


def thumb(path):
    im = Image.open(os.path.join(ROOT, path)).convert('RGB')
    if im.width > WIDTH:
        im = im.resize((WIDTH, int(im.height * WIDTH / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=QUALITY, optimize=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def main():
    rooms = load_js(ROOMS)
    focus = load_js(FOCUS)
    thumbs = {}
    for r in rooms:
        if r.get('thumb') and os.path.exists(os.path.join(ROOT, r['thumb'])):
            thumbs[r['id']] = thumb(r['thumb'])
    html = open(TPL, encoding='utf-8').read()
    html = html.replace('__ROOMS__', json.dumps(rooms, ensure_ascii=False, separators=(',', ':')))
    html = html.replace('__FOCUS__', json.dumps(focus, ensure_ascii=False, separators=(',', ':')))
    html = html.replace('__THUMBS__', json.dumps(thumbs, ensure_ascii=False, separators=(',', ':')))
    open(OUT, 'w', encoding='utf-8').write(html)
    print(f'{OUT} {os.path.getsize(OUT)/1e6:.1f}MB · rooms={len(rooms)} thumbs={len(thumbs)}')


if __name__ == '__main__':
    main()
