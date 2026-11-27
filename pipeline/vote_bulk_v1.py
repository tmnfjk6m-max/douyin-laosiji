#!/usr/bin/env python3
"""批量投票 v3：200 房 × 3 幀，每部位獨立中位數"""
import glob, json, os, statistics as st
import segments_v2 as seg

MIN_N = int(os.environ.get('MIN_N', '2'))

CACHE = 'per_frame_cache.json'

def main():
    rooms = json.load(open('rooms_200.json'))
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    out = []
    for i, r in enumerate(rooms, 1):
        fs = sorted(glob.glob(f'frames4/{r["web_rid"]}/*.jpg'))
        per = {'shoulder': [], 'belly': [], 'leg': []}
        torso, usable, retried = [], 0, 0
        for f in fs:
            key = os.path.basename(os.path.dirname(f)) + '_' + os.path.basename(f)[:-4]
            if key in cache:
                a = cache[key]
            else:
                try:
                    a = seg.analyze(f, 'seg4', rid=f'{r["web_rid"]}_{os.path.basename(f)[:-4]}')
                except Exception as e:
                    a = {'ok': False, 'why': 'crash'}
                cache[key] = a
            if not a or not a.get('ok'): continue
            usable += 1
            retried += 1 if a.get('retried') else 0
            torso.append(a.get('torso', 0))
            for k in per:
                if a.get(k) is not None: per[k].append(a[k])
        rec = {'web_rid': r['web_rid'], 'owner_id': r.get('owner_id'), 'nickname': r.get('nickname'),
               'frames': len(fs), 'usable': usable, 'retried': retried}
        for k, v in per.items():
            rec[k] = round(st.median(v), 3) if v else None
            rec[k + '_n'] = len(v)
            rec[k + '_min'] = min(v) if v else None
            rec[k + '_max'] = max(v) if v else None
        rec['scale_var'] = round(st.pstdev(torso) / st.median(torso), 2) if torso else 0
        rec['publish'] = bool(rec['shoulder'] is not None and rec['shoulder_n'] >= MIN_N)
        out.append(rec)
        if i % 20 == 0: print(f'{i}/200 usable_rooms={sum(1 for x in out if x["usable"]>0)}', flush=True)
    json.dump(cache, open(CACHE, 'w'))
    json.dump(out, open('vote_200.json', 'w'), ensure_ascii=False, indent=1)
    pub = [x for x in out if x['publish']]
    print('FINAL rooms', len(out), 'with_frames', sum(1 for x in out if x['usable'] > 0),
          'publishable', len(pub))
    for k in ('shoulder', 'belly', 'leg'):
        v = [x[k] for x in pub if x.get(k) is not None]
        if v:
            print(k, 'n', len(v), 'median', round(st.median(v), 2),
                  '>=0.30', sum(1 for t in v if t >= 0.30), 'max', max(v))

if __name__ == '__main__':
    main()
