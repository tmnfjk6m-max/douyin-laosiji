import json
import os
import shutil

BASE = os.path.expanduser('~/DoubaoWork/douyin-laosiji')
FRAMES = '/tmp/scan'
TH = 0.30

allp = os.path.join(BASE, 'run/strict_hits_v18_all.json')
rooms_all = json.load(open(allp, encoding='utf-8'))
rooms_src = {str(r.get('web_rid')): r for r in json.load(open(os.path.join(BASE, 'run/rooms_1000_v1.json'), encoding='utf-8'))}


def sustained(x, k):
    return sum(1 for f in x['per_frame'] if f[k] >= TH)


rows = []
for x in rooms_all:
    rid = str(x['web_rid'])
    sh, be, le = x['shoulder'], x['belly'], x['leg']
    fs, fb, fl = sustained(x, 'sh'), sustained(x, 'be'), sustained(x, 'le')
    sus = sum(1 for n in (fs, fb, fl) if n >= 2)
    m = sorted([sh, be, le], reverse=True)
    score = round(sus * 0.5 + m[0] + m[1] * 0.5, 3)
    condA = m[0] >= 0.40 and max(fs, fb, fl) >= 2
    two = [v for v, n in [(sh, fs), (be, fb), (le, fl)] if v >= 0.25 and n >= 2]
    tier = 'A' if condA else ('B' if len(two) >= 2 else 'C')
    rows.append({
        'web_rid': rid, 'title': x.get('title') or rooms_src.get(rid, {}).get('title', ''),
        'nickname': x.get('nickname') or rooms_src.get(rid, {}).get('nickname', ''),
        'stream': x.get('stream') or rooms_src.get(rid, {}).get('stream', ''),
        'user_count_str': x.get('user_count_str') or rooms_src.get(rid, {}).get('user_count_str'),
        'l2_score': score, 'tier': tier,
        'sh': sh, 'be': be, 'le': le, 'fs': fs, 'fb': fb, 'fl': fl,
        'leg_peak': round(max((f['le'] for f in x['per_frame']), default=0), 3),
        'per_frame': x['per_frame'],
    })

rows.sort(key=lambda r: (-r['l2_score'], -r['leg_peak']))
top = rows[:100]
for i, r in enumerate(top, 1):
    r['rank'] = i

outdir = os.path.join(BASE, 'run/l2_review_frames')
os.makedirs(outdir, exist_ok=True)
for r in top:
    d = os.path.join(FRAMES, r['web_rid'])
    imgs = []
    if os.path.isdir(d):
        fs = [f for f in sorted(os.listdir(d)) if f.endswith('.jpg') and '_ann' not in f]
        for j, f in enumerate(fs[:3], 1):
            dst = os.path.join(outdir, '%s_%d.jpg' % (r['web_rid'], j))
            if not os.path.exists(dst):
                shutil.copy(os.path.join(d, f), dst)
            imgs.append('l2_review_frames/%s_%d.jpg' % (r['web_rid'], j))
    r['imgs'] = imgs

json.dump(top, open(os.path.join(BASE, 'run/l2_top100_v1.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('top100 ready, tierA=%d tierB=%d tierC=%d' % (
    sum(1 for r in top if r['tier'] == 'A'),
    sum(1 for r in top if r['tier'] == 'B'),
    sum(1 for r in top if r['tier'] == 'C')))
