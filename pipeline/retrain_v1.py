#!/usr/bin/env python3
"""重訓 v19：用手標標籤（200 筆）訓練邏輯回歸，取代 v18 固定門檻。

子命令：
  feat  -- 抽特徵（labels + 全量待評分房）→ run/feat_v19.json
  train -- 訓練 + CV + recall@K → run/model_v19.json
  apply -- 對待評分房打分 → run/kw_score_v19.json
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
import segments_v18 as seg  # noqa: E402

FEAT = ['sh_med', 'be_med', 'le_med', 'sum_max', 'frames_hit', 'pose_ok', 'front', 'warm', 'edge', 'light']


def extras(path):
    bgr = cv2.imread(path)
    if bgr is None:
        return 0.0, 0.0
    H, W = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    warm = (((h <= 20) | (h >= 160)) & (s > 150) & (v > 180)).mean()
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)[int(H * .6):, :]
    edge = (cv2.Canny(g, 80, 180) > 0).mean()
    return float(warm), float(edge)


def room_feats(frames, rid):
    vals = []
    for p in frames[:3]:
        a = seg.analyze(p, '/tmp/r19', rid) or {}
        ok = bool(a.get('ok'))
        rec = {
            'sh': float(a.get('shoulder') or 0) if ok else 0.0,
            'be': float(a.get('belly') or 0) if ok else 0.0,
            'le': max(float(a.get('leg') or 0), float(a.get('shin') or 0), float(a.get('thigh') or 0)) if ok else 0.0,
            'pose_ok': float(a.get('frame_ok') or 0) if ok else 0.0,
            'front': float(a.get('front') or 0) if ok else 0.0,
            'light': float(a.get('light') or 0) if ok else 0.0,
        }
        w, e = extras(p)
        rec['warm'], rec['edge'] = w, e
        vals.append(rec)
    if not vals:
        return None
    np_ = lambda k: sorted(v[k] for v in vals)[len(vals) // 2]
    f = {
        'sh_med': np_('sh'), 'be_med': np_('be'), 'le_med': np_('le'),
        'sum_max': max(v['sh'] + v['be'] + v['le'] for v in vals),
        'frames_hit': sum(1 for v in vals if (v['sh'] + v['be'] + v['le']) >= 0.30) / len(vals),
        'pose_ok': np_('pose_ok'), 'front': np_('front'), 'warm': np_('warm'),
        'edge': np_('edge'), 'light': np_('light'),
    }
    return f


def frames_of(rid):
    d = '/tmp/scan/' + str(rid)
    fs = sorted(glob.glob(d + '/*.jpg'))
    fs = [f for f in fs if not any(t in f for t in ('_ann', '_shoulder', '_belly', '_leg', '_thigh', '_shin'))]
    if fs:
        return fs[:3]
    return sorted(glob.glob('run/l2_review_frames/%s_*.jpg' % rid))[:3]


def cmd_feat(a):
    new = json.load(open('run/labels/kw_l2_labels_1795843021742.json'))['rooms']
    old = json.load(open('run/labels/l2_labels_20261128_1159.json'))['items']
    pool = []
    for r in new:
        if (r.get('label') or r.get('decision')) in ('keep', 'drop'):
            pool.append({'web_rid': r['web_rid'], 'label': r.get('label') or r.get('decision'), 'src': 'kw'})
    for r in old:
        if (r.get('label') or r.get('decision')) in ('keep', 'drop'):
            pool.append({'web_rid': r['web_rid'], 'label': r.get('label') or r.get('decision'), 'src': 'old'})
    todo = json.load(open(a.all)) if a.all else []
    out = {'labeled': [], 'todo': []}
    done = {}
    for i, r in enumerate(pool, 1):
        rid = str(r['web_rid'])
        fs = frames_of(rid)
        f = room_feats(fs, rid) if fs else None
        if f:
            f.update({'web_rid': rid, 'label': r['label'], 'src': r['src']})
            out['labeled'].append(f)
        if i % 40 == 0:
            print('labeled', i, len(out['labeled']), flush=True)
    if a.cache and os.path.exists(a.cache):
        done = {x['web_rid']: x for x in json.load(open(a.cache)).get('todo', [])}
    for i, r in enumerate(todo, 1):
        rid = str(r['web_rid'])
        if rid in done:
            out['todo'].append(done[rid])
            continue
        fs = frames_of(rid)
        f = room_feats(fs, rid) if fs else None
        if f:
            f['web_rid'] = rid
            out['todo'].append(f)
        if i % 100 == 0:
            print('todo', i, len(out['todo']), flush=True)
            json.dump(out, open(a.cache, 'w'), ensure_ascii=False)
    json.dump(out, open(a.cache, 'w'), ensure_ascii=False)
    print('OUT', a.cache, 'labeled', len(out['labeled']), 'todo', len(out['todo']),
          'keep', sum(1 for x in out['labeled'] if x['label'] == 'keep'))


def cmd_train(a):
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    d = json.load(open(a.cache))['labeled']
    X = np.array([[x[k] for k in FEAT] for x in d], float)
    y = np.array([1 if x['label'] == 'keep' else 0 for x in d])
    clf = make_pipeline(StandardScaler(), LogisticRegression(class_weight='balanced', C=1.0, max_iter=2000))
    auc = cross_val_score(clf, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=7), scoring='roc_auc')
    clf.fit(X, y)
    p = clf.predict_proba(X)[:, 1]
    order = np.argsort(-p)
    rec = {k: int(sum(y[order[:k]])) for k in (20, 50, 100, 200)}
    print('n', len(y), 'pos', int(y.sum()), 'AUC %.3f±%.3f' % (auc.mean(), auc.std()))
    print('recall@K', rec, 'base', int(y.sum()))
    z = clf.named_steps['logisticregression']
    sc = clf.named_steps['standardscaler']
    model = {'feat': FEAT, 'mean': sc.mean_.tolist(), 'scale': sc.scale_.tolist(),
             'w': z.coef_[0].tolist(), 'b': float(z.intercept_[0]), 'auc': float(auc.mean()),
             'n': len(y), 'pos': int(y.sum())}
    json.dump(model, open(a.model, 'w'), ensure_ascii=False, indent=1)
    for k, w in zip(FEAT, model['w']):
        print('  %-10s %+.3f' % (k, w))
    print('OUT', a.model)


def cmd_apply(a):
    m = json.load(open(a.model))
    d = json.load(open(a.cache))['todo']
    base = {str(r['web_rid']): r for r in json.load(open('run/kw_strict_v18_all.json'))}
    out = []
    for x in d:
        z = [(x[k] - mu) / s for k, mu, s in zip(m['feat'], m['mean'], m['scale'])]
        logit = sum(w * v for w, v in zip(m['w'], z)) + m['b']
        p = 1 / (1 + np.exp(-logit))
        r = dict(base.get(x['web_rid'], {}))
        r.update({'web_rid': x['web_rid'], 'p19': round(float(p), 4), 'feat': {k: round(x[k], 3) for k in FEAT}})
        out.append(r)
    out.sort(key=lambda r: -r['p19'])
    json.dump(out, open(a.score, 'w'), ensure_ascii=False, indent=1)
    print('scored', len(out), 'top5', [(round(r['p19'], 3), r['web_rid']) for r in out[:5]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['feat', 'train', 'apply'])
    ap.add_argument('--cache', default='run/feat_v19.json')
    ap.add_argument('--all', default='run/kw_strict_v18_all.json')
    ap.add_argument('--model', default='run/model_v19.json')
    ap.add_argument('--score', default='run/kw_score_v19.json')
    a = ap.parse_args()
    {'feat': cmd_feat, 'train': cmd_train, 'apply': cmd_apply}[a.cmd](a)


if __name__ == '__main__':
    main()
