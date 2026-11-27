#!/usr/bin/env python3
"""露膚度判定 v3：人體解析 body-skin + 以人體框切肩/腹/腿三段（不需姿態）"""
import json, os, sys
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision

MIN_BH = float(os.environ.get('MIN_BH', '0.30'))
SEG = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=mpp.BaseOptions(model_asset_path='models/selfie_multiclass.tflite'),
    output_category_mask=True, running_mode=vision.RunningMode.IMAGE))
BG, HAIR, BODY_SKIN, FACE_SKIN, CLOTHES, OTHER = 0, 1, 2, 3, 4, 5

def analyze(path):
    img = mp.Image.create_from_file(path)
    H, W = img.height, img.width
    mask = SEG.segment(img).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    body = (mask != BG) & (mask != HAIR)
    if body.sum() < 0.01 * H * W: return None
    ys, xs = np.where(body)
    t, b = ys.min(), ys.max(); l, r = xs.min(), xs.max()
    bh, bw = (b - t) / H, (r - l) / W
    if bh < MIN_BH or bw < 0.10: return {'evaluable': False, 'bh': round(bh, 3), 'bw': round(bw, 3)}
    hh = b - t
    bands = {'shoulder': (t + 0.04 * hh, t + 0.20 * hh),
             'belly':    (t + 0.42 * hh, t + 0.58 * hh),
             'leg':      (t + 0.60 * hh, b)}
    yy = np.arange(H).reshape(-1, 1)
    xx = np.arange(W).reshape(1, -1)
    res = {'evaluable': True, 'bh': round(bh, 3), 'bw': round(bw, 3), 'body_px': int(body.sum())}
    for k, (lo, hi) in bands.items():
        zone = (yy >= lo) & (yy <= hi) & (xx >= l) & (xx <= r)
        skin = zone & (mask == BODY_SKIN)
        cloth = zone & ((mask == CLOTHES) | (mask == OTHER))
        d = skin.sum() + cloth.sum()
        res[k] = round(float(skin.sum() / d), 3) if d > 200 else 0.0
    return res

def main(src):
    rows = json.load(open(src)); out = []
    for row in rows:
        img = row.get('img')
        if not img or not os.path.exists(img): continue
        try: a = analyze(img)
        except Exception as e:
            print('ERR', row['web_rid'], str(e)[:50]); continue
        if not a: continue
        row.update(a); out.append(row)
        print(f"{row['web_rid']} eval={a['evaluable']} sh={a.get('shoulder')} be={a.get('belly')} le={a.get('leg')}", flush=True)
    json.dump(out, open(os.environ.get('OUT', 'exposure_v3.json'), 'w'), ensure_ascii=False, indent=1)
    print('done', len(out), 'evaluable', sum(1 for x in out if x.get('evaluable')))

if __name__ == '__main__':
    main(sys.argv[1])
