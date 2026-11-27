#!/usr/bin/env python3
"""露膚度判定 v4：加入「非特寫」與「半身以上」前置門檻"""
import json, os, sys
import numpy as np
import mediapipe as mp
import Quartz, Vision
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision
from Foundation import NSURL

SEG = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=mpp.BaseOptions(model_asset_path='models/selfie_multiclass.tflite'),
    output_category_mask=True, running_mode=vision.RunningMode.IMAGE))
BG, HAIR, BODY_SKIN, FACE_SKIN, CLOTHES, OTHER = 0, 1, 2, 3, 4, 5

def face_rect(path):
    src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(os.path.abspath(path)), None)
    if not src: return None
    cg = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)
    req = Vision.VNDetectFaceRectanglesRequest.alloc().init()
    Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None).performRequests_error_([req], None)
    res = req.results() or []
    if not res: return None
    b = res[0].boundingBox()
    return (b.origin.x, b.origin.y, b.size.width, b.size.height)

def analyze(path):
    img = mp.Image.create_from_file(path)
    H, W = img.height, img.width
    mask = SEG.segment(img).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    body = (mask != BG) & (mask != HAIR)
    if body.sum() < 0.03 * H * W: return {'pass': False, 'why': 'no_body'}
    ys, xs = np.where(body)
    t, b = ys.min(), ys.max(); l, r = xs.min(), xs.max()
    bh, bw = (b - t) / H, (r - l) / W

    fr = face_rect(path)
    if fr is None: return {'pass': False, 'why': 'no_face'}
    fh = fr[3]                      # 臉高（畫面比例）
    ratio = fh / bh if bh > 0 else 9
    if bh < 0.55: return {'pass': False, 'why': 'too_small', 'bh': round(bh, 3)}
    if ratio > 0.40: return {'pass': False, 'why': 'closeup', 'face_body': round(ratio, 2)}

    hh = b - t
    bands = {'shoulder': (t + 0.02 * hh, t + 0.16 * hh),
             'belly':    (t + 0.40 * hh, t + 0.58 * hh),
             'leg':      (t + 0.62 * hh, b)}
    yy = np.arange(H).reshape(-1, 1); xx = np.arange(W).reshape(1, -1)
    out = {'pass': True, 'bh': round(bh, 3), 'face_body': round(ratio, 2)}
    for k, (lo, hi) in bands.items():
        zone = (yy >= lo) & (yy <= hi) & (xx >= l) & (xx <= r)
        skin = zone & (mask == BODY_SKIN)
        cloth = zone & ((mask == CLOTHES) | (mask == OTHER))
        d = skin.sum() + cloth.sum()
        out[k] = round(float(skin.sum() / d), 3) if d > 200 else 0.0
    return out

def main(src):
    rows = json.load(open(src)); out = []
    for row in rows:
        img = row.get('img')
        if not img or not os.path.exists(img): continue
        try: a = analyze(img)
        except Exception as e:
            print('ERR', row['web_rid'], str(e)[:50]); continue
        row.update(a); out.append(row)
        if a.get('pass'):
            print(f"{row['web_rid']} sh={a['shoulder']} be={a['belly']} le={a['leg']}", flush=True)
    json.dump(out, open(os.environ.get('OUT', 'exposure_v4.json'), 'w'), ensure_ascii=False, indent=1)
    ok = [x for x in out if x.get('pass')]
    print('done', len(out), 'pass', len(ok), 'reasons', {r: sum(1 for x in out if x.get('why') == r) for r in ['no_body','no_face','too_small','closeup']})

if __name__ == '__main__':
    main(sys.argv[1])
