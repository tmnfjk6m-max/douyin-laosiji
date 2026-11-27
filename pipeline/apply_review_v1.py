#!/usr/bin/env python3
"""吃審核清單匯出的 JSON，回寫黑名單並可重建首頁。

用法：python pipeline/apply_review_v1.py --marks ~/Downloads/review_marks_v2.json [--rebuild]

產出：
- data/blacklist_v1.json：被標「不好」的 owner_id（每小時合併時自動跳過）
- data/verdicts_v1.json：全部標記（含好／不好／原因／備註），供校準參考
- 終端統計：各誤判原因數量、好／不好比例
"""
import argparse, datetime, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
DATA = os.path.join(SITE, 'data')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--marks', required=True)
    ap.add_argument('--rebuild', action='store_true')
    ap.add_argument('--keep', action='store_true', help='只試算不移出 rooms.js')
    a = ap.parse_args()

    marks = json.load(open(os.path.expanduser(a.marks), encoding='utf-8'))
    items = marks.get('items') or []
    good = [i for i in items if i.get('verdict') == 'good']
    bad = [i for i in items if i.get('verdict') == 'bad']
    reasons = {}
    for i in bad:
        reasons[i.get('reason') or '（未填原因）'] = reasons.get(i.get('reason') or '（未填原因）', 0) + 1

    os.makedirs(DATA, exist_ok=True)
    json.dump({'updated_at': datetime.datetime.now().isoformat(timespec='seconds'),
               'ids': [i['owner_id'] for i in bad]},
              open(os.path.join(DATA, 'blacklist_v1.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'updated_at': datetime.datetime.now().isoformat(timespec='seconds'),
               'items': items}, open(os.path.join(DATA, 'verdicts_v1.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    print(f'標記 {len(items)} 筆：好 {len(good)}、不好 {len(bad)}、其他 {len(items)-len(good)-len(bad)}')
    if reasons:
        print('誤判原因：' + '、'.join(f'{k}×{v}' for k, v in sorted(reasons.items(), key=lambda x: -x[1])))

    if not a.keep and bad:
        rooms_f = os.path.join(DATA, 'rooms.js')
        rooms = json.loads(open(rooms_f, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
        bad_ids = {i['owner_id'] for i in bad}
        kept = [r for r in rooms if r['id'] not in bad_ids]
        open(rooms_f, 'w', encoding='utf-8').write(
            'window.ROOMS = ' + json.dumps(kept, ensure_ascii=False, separators=(',', ':')) + ';\n')
        print(f'rooms.js：{len(rooms)} -> {len(kept)}（移出 {len(rooms)-len(kept)}）')

    if a.rebuild:
        import subprocess
        print(subprocess.run([sys.executable, os.path.join(HERE, 'build_single_v1.py')],
                             capture_output=True, text=True, cwd=SITE).stdout.strip().splitlines()[-1])


if __name__ == '__main__':
    main()
