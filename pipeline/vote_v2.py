#!/usr/bin/env python3
import glob, json, os, statistics as st
import segments_v2 as seg

def main():
    rooms = json.load(open('rooms_multi.json'))
    out = []
    for r in rooms:
        fs = sorted(glob.glob(f'frames3/{r["web_rid"]}/*.jpg'))
        per = {'shoulder': [], 'belly': [], 'leg': []}
        torso, usable, retried = [], 0, 0
        for f in fs:
            a = seg.analyze(f, 'segments3v2', rid=r['web_rid'] + '_' + os.path.basename(f)[:-4])
            if not a or not a.get('ok'): continue
            usable += 1; retried += 1 if a.get('retried') else 0
            torso.append(a.get('torso', 0))
            for k in per:
                if a.get(k) is not None: per[k].append(a[k])
        rec = {'web_rid': r['web_rid'], 'nickname': r.get('nickname'), 'frames': len(fs),
               'usable': usable, 'retried': retried}
        for k, v in per.items():
            rec[k] = round(st.median(v), 3) if v else None
            rec[k + '_n'] = len(v)
            rec[k + '_min'] = min(v) if v else None
            rec[k + '_max'] = max(v) if v else None
        rec['scale_var'] = round(st.pstdev(torso) / st.median(torso), 2) if torso else 0
        out.append(rec)
        print(f"{rec['web_rid']} usable={usable}/{len(fs)} sh={rec['shoulder']}(n{rec['shoulder_n']}) be={rec['belly']}(n{rec['belly_n']}) le={rec['leg']}(n{rec['leg_n']}) var={rec['scale_var']}", flush=True)
    json.dump(out, open('vote_v2.json', 'w'), ensure_ascii=False, indent=1)
    print('rooms', len(out), '| >=3 usable', sum(1 for x in out if x['usable'] >= 3),
          '| total usable', sum(x['usable'] for x in out), '/', sum(x['frames'] for x in out))

if __name__ == '__main__':
    main()
