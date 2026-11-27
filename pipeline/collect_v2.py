#!/usr/bin/env python3
"""採集 v2：房間頁用結構化解析取真實觀看數，並下載封面"""
import glob, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

IP = '43.109.134.18'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

def curl(url, out, referer=None):
    cmd = ['curl', '-sS', '-m', '20', '--resolve', f'live.douyin.com:443:{IP}', '-A', UA,
           '-H', 'Accept-Language: zh-CN,zh;q=0.9', '-o', out, '-w', '%{http_code}']
    if referer: cmd += ['-e', referer]
    cmd.append(url)
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()

def room_stats(html_path, rid):
    import parse_rooms_v3 as p
    try:
        rooms = p.extract_rooms(p.decode_flight(open(html_path, encoding='utf-8', errors='ignore').read()))
    except Exception:
        return {}
    for d in rooms:
        if d.get('web_rid') != rid: continue
        r = d.get('room') or {}
        vs = r.get('room_view_stats') or {}
        st = r.get('stats') or {}
        return {
            'online': vs.get('display_value'),
            'online_str': vs.get('display_long'),
            'hidden': vs.get('is_hidden'),
            'like_count': r.get('like_count'),
            'title_real': r.get('title'),
            'nickname_real': (r.get('owner') or {}).get('nickname'),
            'room_status': r.get('status'),
            'live_mode': r.get('live_room_mode'),
        }
    # fallback：直接抓第一個 room_view_stats
    txt = p.decode_flight(open(html_path, encoding='utf-8', errors='ignore').read())
    m = re.search(r'"room_view_stats":\{"is_hidden":\s*(?:true|false).{0,400}?"display_value":(\d{1,12})', txt, re.S)
    if m:
        return {'online': int(m.group(1)), 'online_str': None, 'fallback': True}
    return {'online': None, 'online_str': None}

def main(limit):
    import parse_rooms_v3 as p
    rooms, seen = [], set()
    for f in sorted(glob.glob('/tmp/dycat_*.html')):
        cat = re.search(r'dycat_(\d+)', f).group(1)
        for r in p.parse(f):
            if r['web_rid'] in seen: continue
            seen.add(r['web_rid']); r['category'] = int(cat); rooms.append(r)
    print('unique rooms from categories:', len(rooms), flush=True)
    rooms = rooms[:limit]

    os.makedirs('covers', exist_ok=True)

    def work(r):
        f = f'/tmp/dyr_{r["web_rid"]}.html'
        code = curl(f'https://live.douyin.com/{r["web_rid"]}', f, referer='https://live.douyin.com/')
        s = room_stats(f, r['web_rid']) if os.path.exists(f) else {}
        os.path.exists(f) and os.remove(f)
        img = f'covers/{r["web_rid"]}.webp'
        if r['cover'] and not os.path.exists(img):
            curl(r['cover'], img)
        return {**r, **s, 'http': code, 'img': img if os.path.exists(img) else None,
                'img_size': os.path.getsize(img) if os.path.exists(img) else 0}

    with ThreadPoolExecutor(max_workers=5) as ex:
        rows = list(ex.map(work, rooms))
    json.dump(rows, open('all_rooms_v2.json', 'w'), ensure_ascii=False, indent=1)
    on = sorted([r.get('online') or 0 for r in rows], reverse=True)
    print('rows', len(rows), 'online top', on[:12])
    print('with img', sum(1 for r in rows if r['img']))

if __name__ == '__main__':
    main(int(sys.argv[1]))
