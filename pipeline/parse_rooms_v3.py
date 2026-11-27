#!/usr/bin/env python3
"""抖音直播頁解析器 v3：先解 flight 區塊，再抽房間物件"""
import json, re, sys

def brace_match(t, s):
    d, i, in_str, esc = 0, s, False, False
    while i < len(t):
        c = t[i]
        if in_str:
            if esc: esc = False
            elif c == '\\': esc = True
            elif c == '"': in_str = False
        else:
            if c == '"': in_str = True
            elif c == '{': d += 1
            elif c == '}':
                d -= 1
                if d == 0: return i
        i += 1
    return -1

def decode_flight(raw):
    """把 self.__pace_f.push([1,"..."]) 的內容解回原始 JSON 文字"""
    out = []
    for m in re.finditer(r'__pace_f\.push\(', raw):
        s = m.end()
        e = -1
        d, i, in_str, esc = 0, s, False, False
        while i < len(raw):
            c = raw[i]
            if in_str:
                if esc: esc = False
                elif c == '\\': esc = True
                elif c == '"': in_str = False
            else:
                if c == '"': in_str = True
                elif c == '[': d += 1
                elif c == ']':
                    d -= 1
                    if d == 0: e = i; break
            i += 1
        if e < 0: continue
        try:
            arr = json.loads(raw[s:e+1])
        except Exception:
            continue
        if len(arr) >= 2 and isinstance(arr[1], str):
            out.append(arr[1])
    return '\n'.join(out)

def extract_rooms(txt):
    opens = [i for i, c in enumerate(txt) if c == '{']
    rooms, seen = [], set()
    idx = 0
    for m in re.finditer(r'"web_rid":"([0-9A-Za-z_\-]{3,})"', txt):
        rid = m.group(1)
        if rid in seen: continue
        while idx < len(opens) and opens[idx] < m.start(): idx += 1
        found = False
        for start in opens[max(0, idx - 400):idx][::-1]:
            end = brace_match(txt, start)
            if end < 0 or end - start < 1500: continue
            try:
                d = json.loads(txt[start:end+1])
            except Exception:
                continue
            if isinstance(d, dict) and d.get('web_rid') == rid:
                rooms.append(d); seen.add(rid); found = True; break
        if not found:
            seen.add(rid)
    return rooms

def normalize(d):
    st = d.get('stats') or {}
    room = d.get('room') or {}
    cover = d.get('cover') or room.get('cover') or {}
    urls = cover.get('url_list') or [] if isinstance(cover, dict) else [cover]
    return {
        'web_rid': d.get('web_rid'),
        'room_id': d.get('id_str') or room.get('id_str'),
        'title': d.get('title') or room.get('title'),
        'nickname': (d.get('owner') or room.get('owner') or {}).get('nickname'),
        'owner_id': str((d.get('owner') or room.get('owner') or {}).get('id_str')
                        or (d.get('owner') or room.get('owner') or {}).get('id') or ''),
        'sec_uid': (d.get('owner') or room.get('owner') or {}).get('sec_uid') or '',
        'avatar': ((d.get('owner') or {}).get('avatar_thumb') or {}).get('url_list', [None])[0],
        'cover': urls[0] if urls else None,
        'total_user': st.get('total_user'),
        'user_count_str': st.get('user_count_str'),
        'like_count': st.get('like_count'),
        'stream': d.get('streamSrc') or room.get('stream_url', {}).get('flv_pull_url', {}).get('FULL_HD1'),
    }

def parse(path):
    raw = open(path, encoding='utf-8', errors='ignore').read()
    rooms = extract_rooms(decode_flight(raw))
    return [normalize(r) for r in rooms]

if __name__ == '__main__':
    rows = parse(sys.argv[1])
    print(json.dumps({'count': len(rows), 'rooms': rows}, ensure_ascii=False, indent=1))
