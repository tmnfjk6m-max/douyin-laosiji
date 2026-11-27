#!/usr/bin/env python3
"""把審核頁匯出的決策落地：更新 rooms.js、追加黑名單、留紀錄、重建首頁。

用法：python3 apply_audit_v1.py [--choice run/audit_choice_v1.json] [--no-build]
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)


def ver_path(base, ext='.js'):
    """不覆蓋舊版：rooms_before_audit_v1.js → v2.js …"""
    i = 1
    while True:
        p = f'{base}_v{i}{ext}'
        if not os.path.exists(p):
            return p
        i += 1


def load_js(p):
    return json.loads(open(p, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))


def dump_js(p, rows):
    open(p, 'w', encoding='utf-8').write('window.ROOMS = ' + json.dumps(rows, ensure_ascii=False) + ';\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--choice', default='run/audit_choice_v1.json')
    ap.add_argument('--no-build', action='store_true')
    a = ap.parse_args()

    ch = json.load(open(a.choice, encoding='utf-8'))
    today = dt.date.today().isoformat()

    rooms_js = 'data/rooms.js'
    rooms = load_js(rooms_js)
    side = json.load(open('data/side_unreviewed_v1.json', encoding='utf-8'))
    idx = {str(r.get('rid')): r for r in rooms + side}

    decisions = ch.get('decisions', [])
    undecided = ch.get('undecided', [])
    d_by_rid = {d['rid']: d['decision'] for d in decisions}
    skip = [d for d in decisions if d['decision'] == 'skip']
    keep = [d for d in decisions if d['decision'] == 'keep']

    # 1. rooms.js：skip 移除，keep / pending 保留
    bak = ver_path('data/rooms_before_audit')
    shutil.copy(rooms_js, bak)
    keep_ids = {str(r.get('rid')) for r in rooms}
    new_rooms = []
    removed = []
    for r in rooms:
        rid = str(r.get('rid'))
        dec = d_by_rid.get(rid, 'undecided')
        if dec == 'skip':
            removed.append(r)
            continue
        r['audit'] = 'keep' if dec == 'keep' else 'pending'
        new_rooms.append(r)
    dump_js(rooms_js, new_rooms)

    # 2. 黑名單追加
    bl = json.load(open('data/blacklist_v2.json', encoding='utf-8'))
    existing = {str(e.get('owner_id')) for e in bl['entries']}
    added = []
    seq = len(bl['entries'])
    for d in skip:
        item = idx.get(d['rid'], {})
        oid = str(item.get('id') or '')
        if not oid or oid in existing:
            continue
        seq += 1
        bl['entries'].append({
            'id': f'blk_{dt.datetime.now():%Y%m%d}_{seq:04d}',
            'owner_id': oid,
            'date': today,
            'verdict': '使用者判定跳过',
            'reason': '審核頁人工標記 skip',
            'by': '使用者人工判定',
            'action': '加入黑名单；重扫/每小时新增时跳过；首页移除',
            'note': '審核頁 review_audit_v1 匯出，僅保留判定與處置'
        })
        existing.add(oid)
        added.append({'rid': d['rid'], 'owner_id': oid, 'name': d.get('name')})
        if item:
            item['_skipped'] = True

    json.dump(bl, open('data/blacklist_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # 3. 紀錄檔
    rec = {
        'source': ch.get('source'), 'exported_at': ch.get('exported_at'),
        'applied_at': dt.datetime.now().isoformat(timespec='seconds'),
        'counts': {'keep': len(keep), 'skip': len(skip), 'undecided': len(undecided)},
        'rooms_before': bak, 'rooms_after': len(new_rooms),
        'removed_from_onsite': [{'rid': r['rid'], 'name': r.get('name')} for r in removed],
        'blacklist_added': added,
        'kept': [{'rid': k['rid'], 'name': k.get('name')} for k in keep],
        'undecided': [{'rid': u['rid'], 'name': u.get('name')} for u in undecided],
    }
    recp = 'data/audit_choices_v1.json'
    json.dump(rec, open(recp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 未審核池清空（9 間已全部判定）
    json.dump([], open('data/side_unreviewed_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'keep={len(keep)} skip={len(skip)} undecided={len(undecided)}')
    print(f'rooms {len(rooms)} -> {len(new_rooms)} | blacklist +{len(added)} (total {len(bl["entries"])})')
    print(f'backup={bak} record={recp}')

    if not a.no_build:
        r = subprocess.run([sys.executable, 'pipeline/build_single_v1.py'], capture_output=True, text=True)
        print((r.stdout or r.stderr).strip()[-160:])


if __name__ == '__main__':
    main()
