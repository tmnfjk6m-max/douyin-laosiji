#!/usr/bin/env python3
"""多幀投票 v1：每個部位獨立取中位數，不因整幀不合格而丟棄"""
import glob, json, os, statistics as st
import segments_v1 as seg

def main():
    rooms = json.load(open('rooms_multi.json'))
    out = []
    for r in rooms:
        fs = sorted(glob.glob(f'frames3/{r["web_rid"]}/*.jpg'))
        per = {'shoulder': [], 'belly': [], 'leg': []}
        torso = []; usable = 0
        for f in fs:
            a = seg.analyze(f, 'segments3', rid=r['web_rid'] + '_' + os.path.basename(f)[:-4])
            if not a or not a.get('ok'): continue
            usable += 1
            torso.append(a.get('torso', 0))
            for k in per:
                if a.get(k) is not None: per[k].append(a[k])
        rec = {'web_rid': r['web_rid'], 'nickname': r.get('nickname'), 'frames': len(fs), 'usable': usable}
        for k, v in per.items():
            if v:
                rec[k] = round(st.median(v), 3)
                rec[k + '_n'] = len(v)
                rec[k + '_min'] = min(v); rec[k + '_max'] = max(v)
            else:
                rec[k] = None; rec[k + '_n'] = 0
        rec['torso_median'] = round(st.median(torso), 1) if torso else 0
        rec['scale_var'] = round(st.pstdev(torso) / st.median(torso), 2) if torso else 0
        out.append(rec)
        print(f"{rec['web_rid']} sh={rec['shoulder']}(n{rec['shoulder_n']}) be={rec['belly']}(n{rec['belly_n']}) le={rec['leg']}(n{rec['leg_n']}) scaleVar={rec['scale_var']}", flush=True)
    json.dump(out, open('vote_v1.json', 'w'), ensure_ascii=False, indent=1)
    print('rooms', len(out), 'with >=3 frames usable', sum(1 for x in out if x['usable'] >= 3))

if __name__ == '__main__':
    main()
