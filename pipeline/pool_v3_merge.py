import json
import os

BASE = os.path.expanduser('~/DoubaoWork/douyin-laosiji')
old = json.load(open(os.path.join(BASE, 'run/rooms_1000_v1.json'), encoding='utf-8'))
app = json.load(open(os.path.join(BASE, 'run/app_rooms_v1.json'), encoding='utf-8'))
new = json.load(open(os.path.join(BASE, 'run/cat_v2.json'), encoding='utf-8'))

old_rid = {str(r['web_rid']) for r in old if r.get('web_rid')}
new_rid = {str(r['web_rid']) for r in new}
add = [r for r in new if str(r.get('web_rid')) not in old_rid]

KW = ['舞蹈', '舞', '颜值', '顏值', '颜', '写真', '寫真', '菜单', '菜單', '体力', '體力', '健身', '瑜伽', '燃脂', '普拉提', '跳操', '擦边', '擦邊']
buckets = {}
for r in add:
    t = (r.get('title') or '') + ' ' + (r.get('nickname') or '')
    hit = [k for k in KW if k in t]
    for k in hit:
        buckets.setdefault(k, []).append(r)
    r['kw_tags'] = hit

merged = old + [dict(r, src='cat_v2') for r in add]
json.dump(merged, open(os.path.join(BASE, 'run/pool_v3_all.json'), 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(add, open(os.path.join(BASE, 'run/pool_v3_new.json'), 'w', encoding='utf-8'), ensure_ascii=False)

kw_rows = sorted([r for r in add if r['kw_tags']], key=lambda r: len(r['kw_tags']), reverse=True)
json.dump(kw_rows, open(os.path.join(BASE, 'run/pool_v3_kw.json'), 'w', encoding='utf-8'), ensure_ascii=False)

print('cat_v2=%d add_new=%d merged_pool=%d app_pool=%d' % (len(new), len(add), len(merged), len(app)))
print('kw_rows=%d' % len(kw_rows))
for k, v in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
    print('  %s=%d' % (k, len(v)))
