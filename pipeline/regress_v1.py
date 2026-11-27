"""固定回歸集：跑 data/refs_v1.json 內所有範例幀，輸出三段分數與 tier。
用法：python3 pipeline/regress_v1.py [--scorer v7]
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scorer', default='v7')
    ap.add_argument('--json', default='data/refs_v1.json')
    a = ap.parse_args()
    seg = __import__('segments_' + a.scorer)
    refs = json.load(open(a.json, encoding='utf-8'))['refs']
    bad = 0
    print(f'scorer=segments_{a.scorer}')
    print(f'{"id":16s} {"tier":9s} expect    sh    be    leg   ')
    for r in refs:
        out = seg.analyze(r['file'], '/tmp/regress_ann', r['id']) or {}
        tier = out.get('tier') or 'none'
        ok = tier == r['expect']
        if not ok and not r.get('known_fp'):
            bad += 1
        print(f"{r['id']:16s} {str(out.get('tier')):9s} {r['expect']:9s} "
              f"{out.get('shoulder') or 0:5.2f} {out.get('belly') or 0:5.2f} {out.get('leg') or 0:5.2f} "
              f"{'OK' if ok else ('FP-known' if r.get('known_fp') else 'MISMATCH')}")
    print(f'FAIL={bad} / {len(refs)}')

if __name__ == '__main__':
    main()
