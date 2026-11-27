#!/usr/bin/env python3
"""從 live.douyin.com 分類頁 HTML 抽出直播間物件（v2：向外回溯找完整物件）"""
import json, re, sys

def load(path):
    h = open(path, encoding='utf-8', errors='ignore').read()
    for _ in range(3):
        h = h.replace('\\\\"', '"').replace('\\"', '"')
    h = h.replace('\\u0026', '&').replace('\\/', '/')
    return h

def match(text, start):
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
                if depth == 0: return i
        i += 1
    return -1

def sanitize(s):
    s = s.replace('$undefined', 'null')
    return s

def extract(text):
    opens = [m.start() for m in re.finditer('{', text)]
    rooms, seen = [], set()
    for m in re.finditer(r'"web_rid":"([0-9A-Za-z_\-]{3,})"', text):
        rid0 = m.group(1)
        if rid0 in seen: continue
        cand = [o for o in opens if o < m.start()][-400:]
        for start in reversed(cand):
            end = match(text, start)
            if end < 0 or end - start < 2000: continue
            try:
                d = json.loads(sanitize(text[start:end+1]))
            except Exception:
                continue
            if isinstance(d, dict) and d.get('web_rid') == rid0:
                rooms.append(d); seen.add(rid0); break
    return rooms

def main(path):
    t = load(path)
    rooms = extract(t)
    out = []
    for d in rooms:
        st = d.get('stats') or {}
        cover = d.get('cover') or {}
        urls = cover.get('url_list') or []
        out.append({
            'web_rid': d.get('web_rid'),
            'title': d.get('title'),
            'nickname': (d.get('owner') or {}).get('nickname'),
            'cover': urls[0] if urls else None,
            'total_user': st.get('total_user'),
            'user_count_str': st.get('user_count_str'),
            'like_count': st.get('like_count'),
            'stream': d.get('streamSrc'),
        })
    print(json.dumps({'count': len(out), 'rooms': out}, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main(sys.argv[1])
