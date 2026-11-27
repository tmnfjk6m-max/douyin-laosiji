#!/usr/bin/env python3
"""把掃描出的合格房間併入站內 data/rooms.js，並產生 480px 縮圖。

用法：python3 merge_hits_v1.py --hits run/hits_v1.json [--top 30]
"""
import argparse, json, os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
DATA = os.path.join(SITE, 'data', 'rooms.js')
THUMBS = os.path.join(SITE, 'assets', 'thumbs')


def load():
    raw = open(DATA, encoding='utf-8').read()
    return json.loads(raw.split('=', 1)[1].strip().rstrip(';'))


def make_thumb(rid):
    src = f'/tmp/scan/{rid}/01.jpg'
    if not os.path.exists(src):
        return None
    im = Image.open(src).convert('RGB')
    w, h = im.size
    nw = 480
    im = im.resize((nw, max(1, int(h * nw / w))), Image.LANCZOS)
    os.makedirs(THUMBS, exist_ok=True)
    out = os.path.join(THUMBS, f'{rid}.jpg')
    im.save(out, 'JPEG', quality=78)
    return f'assets/thumbs/{rid}.jpg'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hits', required=True)
    ap.add_argument('--top', type=int, default=0, help='只取分數最高的 N 筆（0=全部）')
    a = ap.parse_args()
    hits = json.load(open(a.hits, encoding='utf-8'))
    bl_path = os.path.join(SITE, 'data', 'blacklist_v1.json')
    black = set()
    if os.path.exists(bl_path):
        black = {str(x) for x in json.load(open(bl_path, encoding='utf-8')).get('ids', [])}
    hits = [h for h in hits if str(h['owner_id']) not in black]
    hits.sort(key=lambda x: (-(x.get('t1') or 0), -(x.get('mx') or 0)))
    rooms = load()
    have = {str(r['id']) for r in rooms}
    added = 0
    for h in hits:
        oid = str(h['owner_id'])
        if oid in have:
            continue
        rid = str(h['web_rid'])
        t = make_thumb(rid)
        rooms.append({
            'id': oid, 'rid': rid, 'name': h.get('nickname') or '主播',
            'title': h.get('title') or '',
            'sh': h.get('shoulder_max', h['shoulder']), 'be': h.get('belly_max', h['belly']),
            'le': h.get('leg_max', h['leg']),
            'thumb': t, 'url': f'https://live.douyin.com/{rid}',
            'mx': max(h.get('shoulder_max', 0), h.get('belly_max', 0), h.get('leg_max', 0)),
            'one': True, 'pub': True, 't1': h.get('t1'),
        })
        have.add(oid)
        added += 1
        if a.top and added >= a.top:
            break
    rooms.sort(key=lambda r: (-(r.get('t1') or 0), -(r.get('mx') or 0)))
    with open(DATA, 'w', encoding='utf-8') as f:
        f.write('window.ROOMS = ' + json.dumps(rooms, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'added={added} total={len(rooms)} -> {DATA}')


if __name__ == '__main__':
    main()
