#!/usr/bin/env python3
"""第二輪審核落地（pending 8 間）：更新 rooms.js、追加黑名單、紀錄、重建首頁。

用法：python3 apply_audit_v2.py [--choice run/audit_choice_v2.json]
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
import apply_audit_v1 as A  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--choice', default='run/audit_choice_v2.json')
    a = ap.parse_args()

    ch = json.load(open(a.choice, encoding='utf-8'))
    today = dt.date.today().isoformat()

    # 上一輪的紀錄用來補 owner_id（該輪已寫入黑名單者可直接比對 rid）
    prev = {}
    if os.path.exists('data/audit_choices_v2.json'):
        prev = json.load(open('data/audit_choices_v2.json', encoding='utf-8'))

    rooms = A.load_js('data/rooms.js')
    idx = {str(r.get('rid')): r for r in rooms}
    d = {x['rid']: x['decision'] for x in ch.get('decisions', [])}

    bak = A.ver_path('data/rooms_before_audit2')
    shutil.copy('data/rooms.js', bak)

    new_rooms, removed = [], []
    for r in rooms:
        rid = str(r.get('rid'))
        dec = d.get(rid, 'undo')
        if dec == 'skip':
            removed.append(r)
            continue
        r['audit'] = 'keep' if dec == 'keep' else 'pending'
        new_rooms.append(r)
    A.dump_js('data/rooms.js', new_rooms)

    bl = json.load(open('data/blacklist_v2.json', encoding='utf-8'))
    existing = {str(e.get('owner_id')) for e in bl['entries']}
    added = []
    seq = len(bl['entries'])
    for r in removed:
        oid = str(r.get('id') or '')
        if not oid or oid in existing:
            continue
        seq += 1
        bl['entries'].append({
            'id': f'blk_{dt.datetime.now():%Y%m%d}_{seq:04d}',
            'owner_id': oid, 'date': today,
            'verdict': '使用者判定跳过',
            'reason': '第二輪審核頁人工標記 skip（依截圖判定）',
            'by': '使用者人工判定',
            'action': '加入黑名单；重扫/每小时新增时跳过；首页移除',
            'note': '審核頁 review_audit_v2 匯出，僅保留判定與處置'
        })
        existing.add(oid)
        added.append({'rid': r['rid'], 'owner_id': oid, 'name': r.get('name')})
    json.dump(bl, open('data/blacklist_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    rec = {
        'source': ch.get('source'), 'exported_at': ch.get('exported_at'),
        'applied_at': dt.datetime.now().isoformat(timespec='seconds'),
        'note': ch.get('note'),
        'counts': {'keep': sum(1 for v in d.values() if v == 'keep'),
                   'skip': sum(1 for v in d.values() if v == 'skip'),
                   'undecided': len(ch.get('undecided', []))},
        'rooms_before': bak, 'rooms_after': len(new_rooms),
        'removed_from_onsite': [{'rid': r['rid'], 'name': r.get('name')} for r in removed],
        'blacklist_added': added,
        'final_rooms': [{'rid': r['rid'], 'name': r.get('name'), 'mx': r.get('mx')} for r in new_rooms]
    }
    json.dump(rec, open('data/audit_choices_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'keep={rec["counts"]["keep"]} skip={rec["counts"]["skip"]} rooms {len(rooms)} -> {len(new_rooms)}')
    print(f'blacklist +{len(added)} total={len(bl["entries"])} backup={bak}')
    r = subprocess.run([sys.executable, 'pipeline/build_single_v1.py'], capture_output=True, text=True)
    print((r.stdout or r.stderr).strip()[-150:])


if __name__ == '__main__':
    main()
