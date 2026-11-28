#!/usr/bin/env python3
"""v3 新增審核落地：把 keep 併入 rooms.js、skip 進黑名單、備份、紀錄、重建首頁。

用法：
  python3 pipeline/apply_audit_v3.py --choice run/audit_choice_v3.json \
      --hits run/new_hits_v2.json [--no-build]

行為：
  - keep：若 rid 不在 rooms.js，則新增一筆（id=owner_id、縮圖從 /tmp/scan/<rid>/01.jpg）
          若已在 rooms.js，則把 audit 改為 keep
  - skip：從 rooms.js 移除（若在站），並按 owner_id 追加黑名單（去重）
  - 備份 data/rooms_before_audit3_vN.js、紀錄 data/audit_choices_v3.json
  - 預設重跑 build_single_v1.py 重建首頁
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
import apply_audit_v1 as A  # noqa: E402

THUMBS = os.path.join(SITE, 'assets', 'thumbs')
FRAMES = '/tmp/scan'


def make_thumb(rid):
    src = f'{FRAMES}/{rid}/01.jpg'
    if not os.path.exists(src):
        fs = sorted(f for f in os.listdir(f'{FRAMES}/{rid}') if f.endswith('.jpg')) if os.path.isdir(f'{FRAMES}/{rid}') else []
        if not fs:
            return None
        src = f'{FRAMES}/{rid}/{fs[0]}'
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
    ap.add_argument('--choice', default='run/audit_choice_v3.json')
    ap.add_argument('--hits', default='run/new_hits_v2.json')
    ap.add_argument('--no-build', action='store_true')
    a = ap.parse_args()

    ch = json.load(open(a.choice, encoding='utf-8'))
    hits = json.load(open(a.hits, encoding='utf-8'))
    hby = {str(h.get('web_rid')): h for h in hits}
    today = dt.date.today().isoformat()

    rooms = A.load_js('data/rooms.js')
    have = {str(r.get('rid')) for r in rooms}
    bak = A.ver_path('data/rooms_before_audit3')
    shutil.copy('data/rooms.js', bak)

    decisions = ch.get('decisions', [])
    keep = [d for d in decisions if d['decision'] == 'keep']
    skip = [d for d in decisions if d['decision'] == 'skip']
    undecided = ch.get('undecided', [])

    # 1) keep：新增或標記
    kept_rows, skipped_onsite = [], []
    for d in keep:
        rid = str(d['rid'])
        h = hby.get(rid, {})
        if rid in have:
            for r in rooms:
                if str(r.get('rid')) == rid:
                    r['audit'] = 'keep'
                    kept_rows.append(r)
            continue
        oid = str(d.get('owner_id') or h.get('owner_id') or '')
        if not oid:
            print(f'WARN keep without owner_id rid={rid}')
            continue
        thumb = make_thumb(rid)
        row = {
            'id': oid, 'rid': rid, 'name': h.get('nickname') or d.get('name') or '主播',
            'title': h.get('title') or '',
            'sh': h.get('shoulder_max', 0), 'be': h.get('belly_max', 0), 'le': h.get('leg_max', 0),
            'thumb': thumb, 'url': f'https://live.douyin.com/{rid}',
            'mx': max(h.get('shoulder_max', 0), h.get('belly_max', 0), h.get('leg_max', 0)),
            'one': True, 'pub': True, 't1': h.get('t1'), 'audit': 'keep',
        }
        rooms.append(row)
        have.add(rid)
        kept_rows.append(row)

    # 2) skip：從首頁移除 + 黑名單
    drop = {str(d['rid']) for d in skip}
    new_rooms = []
    for r in rooms:
        if str(r.get('rid')) in drop:
            skipped_onsite.append(r)
            continue
        new_rooms.append(r)
    new_rooms.sort(key=lambda r: (-(r.get('mx') or 0), -(r.get('t1') or 0)))
    A.dump_js('data/rooms.js', new_rooms)

    bl = json.load(open('data/blacklist_v2.json', encoding='utf-8'))
    existing = {str(e.get('owner_id')) for e in bl['entries'] if e.get('owner_id')}
    added = []
    seq = len(bl['entries'])
    for d in skip:
        rid = str(d['rid'])
        oid = str(d.get('owner_id') or hby.get(rid, {}).get('owner_id') or '')
        if oid and oid in existing:
            continue
        if not oid:
            # 無 owner_id 時退回用 rid 佔位，避免重複入選
            oid = ''
        seq += 1
        entry = {
            'id': f'blk_{dt.datetime.now():%Y%m%d}_{seq:04d}', 'owner_id': oid,
            'date': today, 'verdict': '使用者判定跳过',
            'reason': '第三輪新增審核頁人工標記 skip（依截圖判定）',
            'by': '使用者人工判定',
            'action': '加入黑名单；重扫/每小时新增时跳过；首页移除',
            'note': '審核頁 review_audit_v3 匯出，僅保留判定與處置',
            'rid': rid, 'name': d.get('name'),
        }
        bl['entries'].append(entry)
        if oid:
            existing.add(oid)
        added.append({'rid': rid, 'owner_id': oid, 'name': d.get('name')})
    json.dump(bl, open('data/blacklist_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    rec = {
        'source': ch.get('source'), 'exported_at': ch.get('exported_at'),
        'applied_at': dt.datetime.now().isoformat(timespec='seconds'),
        'counts': {'keep': len(keep), 'skip': len(skip), 'undecided': len(undecided)},
        'rooms_before': bak, 'rooms_after': len(new_rooms),
        'added_to_onsite': [{'rid': r['rid'], 'name': r.get('name'), 'mx': r.get('mx')} for r in kept_rows],
        'removed_from_onsite': [{'rid': r['rid'], 'name': r.get('name')} for r in skipped_onsite],
        'blacklist_added': added,
        'undecided': [{'rid': u['rid'], 'name': u.get('name')} for u in undecided],
    }
    json.dump(rec, open('data/audit_choices_v3.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'keep={len(keep)} skip={len(skip)} undecided={len(undecided)}')
    print(f'rooms {len(rooms)} -> {len(new_rooms)} | blacklist +{len(added)} (total {len(bl["entries"])})')
    print(f'backup={bak} record=data/audit_choices_v3.json')

    if not a.no_build:
        r = subprocess.run([sys.executable, 'pipeline/build_single_v1.py'], capture_output=True, text=True)
        print((r.stdout or r.stderr).strip()[-200:])


if __name__ == '__main__':
    main()
