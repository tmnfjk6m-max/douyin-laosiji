#!/usr/bin/env python3
"""每小時定時版：分類頁輪替 → 抽幀打分 → 合格房間併站 → 重建單檔。

用法：python hourly_run_v2.py --want 5 [--cats 12] [--max-batches 6] [--budget 2400]

設計要點
- 分類頁 id 用游標輪替（run/cursor.json），每批預設 12 個分類 ≈ 180 張卡 ≈ 130 位新主播
- 命中不足 --want 就續抓下一批，直到達標、批數或時間預算用盡
- 命中率參考值 3.8%，5 間 ≈ 掃 150 間，正常 1–2 批可達標
"""
import argparse, json, os, subprocess, sys, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
RUN = os.path.join(SITE, 'run', 'hourly')
CURSOR = os.path.join(SITE, 'run', 'cursor.json')
LOG = os.path.join(SITE, 'docs', 'hourly_log.tsv')
PY = sys.executable


def sh(args, timeout=None):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=SITE)
    return p.returncode, p.stdout + p.stderr


def load_cursor():
    if os.path.exists(CURSOR):
        return int(json.load(open(CURSOR)).get('next_cat', 1))
    return 1


def save_cursor(v):
    os.makedirs(os.path.dirname(CURSOR), exist_ok=True)
    json.dump({'next_cat': v}, open(CURSOR, 'w'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--want', type=int, default=5)
    ap.add_argument('--cats', type=int, default=12)
    ap.add_argument('--max-batches', type=int, default=6)
    ap.add_argument('--budget', type=int, default=2400, help='總秒數預算')
    ap.add_argument('--ff', type=int, default=6)
    ap.add_argument('--sc', type=int, default=5)
    ap.add_argument('--max-cat', type=int, default=400)
    a = ap.parse_args()

    t0 = time.time()
    os.makedirs(RUN, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%H%M%S')
    cursor = load_cursor()
    hits, scanned, cards = [], 0, 0
    batches = 0

    for b in range(a.max_batches):
        if len(hits) >= a.want or time.time() - t0 > a.budget:
            break
        start = cursor
        end = min(cursor + a.cats - 1, a.max_cat)
        if end < start:
            break
        room_f = os.path.join(RUN, f'rooms_{stamp}_{b}.json')
        hit_f = os.path.join(RUN, f'hits_{stamp}_{b}.json')
        rc, out = sh([PY, os.path.join(HERE, 'collect_cat_v1.py'),
                      '--start', str(start), '--end', str(end), '--out', room_f, '--gap', '0.5'])
        if rc != 0 or not os.path.exists(room_f):
            print(f'[{b}] collect fail: {out.strip().splitlines()[-1:]}', flush=True)
            cursor = start + a.cats
            save_cursor(cursor)
            continue
        rooms = json.load(open(room_f))
        cards += len(rooms)
        rc, out = sh([PY, os.path.join(HERE, 'scan_new_v4.py'), '--rooms', room_f, '--scorer', 'v15',
                      '--out', hit_f, '--ff', str(a.ff), '--sc', str(a.sc)], timeout=1800)
        n_scanned = 0
        for line in out.splitlines():
            if line.startswith('frames_ok='):
                n_scanned = int(line.split('=')[1].strip() or 0)
        scanned += n_scanned
        got = []
        if os.path.exists(hit_f):
            got = json.load(open(hit_f))
        hits += got
        batches += 1
        cursor = end + 1
        if cursor > a.max_cat:
            cursor = 1
        save_cursor(cursor)
        print(f'[{b}] cats {start}-{end} cards={len(rooms)} scanned={n_scanned} '
              f'new={len(got)} hits={len(hits)}/{a.want} t={int(time.time()-t0)}s', flush=True)

    added = 0
    if hits:
        hf = os.path.join(RUN, f'combined_{stamp}.json')
        json.dump(hits, open(hf, 'w', encoding='utf-8'), ensure_ascii=False)
        rc, out = sh([PY, os.path.join(HERE, 'merge_hits_v2.py'), '--hits', hf])
        if rc == 0:
            added = int(out.split('added=')[1].split()[0])
        rc, out = sh([PY, os.path.join(HERE, 'build_single_v1.py')])
        build_msg = out.strip().splitlines()[-1] if out.strip() else 'build fail'
    else:
        build_msg = 'no hits, build skipped'

    rows = 0
    if os.path.exists(os.path.join(SITE, 'data', 'rooms.js')):
        raw = open(os.path.join(SITE, 'data', 'rooms.js'), encoding='utf-8').read()
        rows = len(json.loads(raw.split('=', 1)[1].strip().rstrip(';')))
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write('\t'.join([datetime.datetime.now().isoformat(timespec='seconds'),
                           f'cards={cards}', f'scanned={scanned}', f'hit={len(hits)}',
                           f'added={added}', f'total={rows}']) + '\n')
    print(f'DONE batches={batches} hits={len(hits)} added={added} total={rows} '
          f'elapsed={int(time.time()-t0)}s · {build_msg}', flush=True)


if __name__ == '__main__':
    main()
