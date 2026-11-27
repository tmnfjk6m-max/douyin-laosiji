#!/usr/bin/env python3
"""從 live.douyin.com 分類頁 HTML 抽出直播間物件（v1）"""
import json, re, sys

def load(path):
    h = open(path, encoding='utf-8', errors='ignore').read()
    # RSC flight 字串是二次轉義，先還原
    for _ in range(3):
        h = h.replace('\\\\"', '"').replace('\\"', '"')
        h = h.replace('\\u0026', '&').replace('\\/', '/')
    return h

def objects(text, anchor='"web_rid"'):
    """以 anchor 為線索，向前找物件起點，向後做括號配對"""
    out = []
    for m in re.finditer(re.escape(anchor), text):
        start = text.rfind('{', 0, m.start())
        # 往前多退幾層，找最外層的房間物件
        depth, i, in_str, esc = 0, start, False, False
        while i < len(text):
            c = text[i]
            if in_str:
                if esc: esc = False
                elif c == '\\': esc = True
                elif c == '"': in_str = False
            else:
                if c == '"': in_str = True
                elif c == '{': depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        out.append(text[start:i+1]); break
            i += 1
    return out

def sanitize(s):
    s = s.replace('$undefined', 'null').replace('"$null"', 'null')
    s = re.sub(r'\\u[0-9a-fA-F]{4}', lambda m: m.group(0).encode().decode('unicode_escape'), s)
    return s

def main(path):
    t = load(path)
    raws = objects(t)
    rooms, seen = [], set()
    for r in raws:
        try:
            d = json.loads(sanitize(r))
        except Exception:
            continue
        rid = d.get('web_rid')
        if not rid or rid in seen:
            continue
        seen.add(rid)
        st = d.get('stats') or {}
        cover = d.get('cover') or {}
        urls = cover.get('url_list') or []
        rooms.append({
            'web_rid': rid,
            'room_id': d.get('id_str') or (d.get('room') or {}).get('id_str'),
            'title': d.get('title') or (d.get('room') or {}).get('title'),
            'nickname': (d.get('owner') or {}).get('nickname'),
            'cover': urls[0] if urls else None,
            'total_user': st.get('total_user'),
            'user_count_str': st.get('user_count_str'),
            'like_count': st.get('like_count'),
            'stream': d.get('streamSrc'),
        })
    print(json.dumps({'count': len(rooms), 'rooms': rooms}, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main(sys.argv[1])
