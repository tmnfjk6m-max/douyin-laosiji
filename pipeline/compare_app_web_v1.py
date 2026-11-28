import json
import os
import sys

base = os.path.expanduser('~/DoubaoWork/douyin-laosiji')
app_d = json.load(open(os.path.join(base, 'run/app_rooms_v1.json')))
web = json.load(open(os.path.join(base, 'run/rooms_1000_v1.json')))

app_rids = set(app_d.keys())
web_rids = set(str(r.get('web_rid')) for r in web if r.get('web_rid'))

app1000 = sorted(app_rids)[:1000]
ov = app_rids & web_rids
ov1000 = set(app1000) & web_rids

out = {
    'app_unique_total': len(app_rids),
    'app_first1000': len(app1000),
    'web_total': len(web_rids),
    'overlap_total': len(ov),
    'overlap_in_first1000': len(ov1000),
    'app_only_total': len(app_rids - web_rids),
    'web_only_total': len(web_rids - app_rids),
    'app_titled': sum(1 for v in app_d.values() if v.get('title')),
    'overlap_ratio_first1000': round(len(ov1000) / 1000, 4),
}

with open(os.path.join(base, 'run/app_vs_web_v1.json'), 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

rows = []
for rid in app1000:
    v = app_d.get(rid, {})
    rows.append({'web_rid': rid, 'title': v.get('title', ''), 'anchor': v.get('anchor', ''), 'src': v.get('src', ''), 'in_web_pool': rid in web_rids})

with open(os.path.join(base, 'run/app_rooms_1000_v1.json'), 'w') as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)

print(json.dumps(out, ensure_ascii=False))
