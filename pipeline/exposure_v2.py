#!/usr/bin/env python3
"""露膚度判定 v2：mediapipe 人體解析（body-skin 類別）+ 姿態三段"""
import json, os, sys
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision

MIN_BH = 0.45
SEG_MODEL = 'models/selfie_multiclass.tflite'
POSE_MODEL = 'models/pose_lite.task'

SEG = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=mpp.BaseOptions(model_asset_path=SEG_MODEL),
    output_category_mask=True, running_mode=vision.RunningMode.IMAGE))
POSE = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
    base_options=mpp.BaseOptions(model_asset_path=POSE_MODEL),
    running_mode=vision.RunningMode.IMAGE, num_poses=1))

BG, HAIR, BODY_SKIN, FACE_SKIN, CLOTHES, OTHER = 0, 1, 2, 3, 4, 5

def bands_from_pose(lm, H):
    """回傳 (sh_y, hip_y, knee_y, sh_x_span) 正規化座標（原點左上）"""
    def p(i): return (lm[i].x, lm[i].y, lm[i].visibility)
    sh = [p(11), p(12)]
    hip = [p(23), p(24)]
    knee = [p(25), p(26)]
    if min(*[s[2] for s in sh]) < 0.3 or min(*[h[2] for h in hip]) < 0.3:
        return None
    sh_y = min(s[1] for s in sh); hip_y = max(h[1] for h in hip)
    knee_y = max(k[1] for k in knee) if min(k[2] for k in knee) > 0.3 else min(1.0, hip_y + 0.35)
    x0 = min(s[0] for s in sh); x1 = max(s[0] for s in sh)
    if hip_y <= sh_y: return None
    return sh_y, hip_y, knee_y, (x0, x1)

def analyze(path):
    img = mp.Image.create_from_file(path)
    H, W = img.height, img.width
    mask = SEG.segment(img).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    body = (mask != BG)
    if body.sum() < 0.02 * H * W: return None
    ys, xs = np.where(body)
    bh = (ys.max() - ys.min()) / H; bw = (xs.max() - xs.min()) / W
    cover = 'close' if (bh < 0.30 or bw < 0.20) else 'body'

    lm = None
    res = POSE.detect(img)
    if res.pose_landmarks: lm = res.pose_landmarks[0]
    b = bands_from_pose(lm, H) if lm else None
    if b is None or bh < MIN_BH:
        return {'cover': 'nopose', 'bh': round(bh, 3), 'bw': round(bw, 3), 'pose': False,
                'shoulder': 0.0, 'belly': 0.0, 'leg': 0.0, 'evaluable': False}
    if False:
        top, bot = ys.min() / H, ys.max() / H
        sh_y = top + 0.12 * (bot - top); hip_y = top + 0.55 * (bot - top); knee_y = bot
        span = (xs.min() / W, xs.max() / W)
    else:
        sh_y, hip_y, knee_y, span = b
    sh_y = max(1e-3, min(0.98, sh_y)); hip_y = max(sh_y + 1e-3, min(0.99, hip_y))
    knee_y = max(hip_y + 1e-3, min(1.0, knee_y))
    x0, x1 = span; padv = 0.06
    x0 = max(0.0, x0 - padv); x1 = min(1.0, x1 + padv)

    def ratio(lo, hi):
        yy = np.arange(H).reshape(-1, 1) / H
        xx = np.arange(W).reshape(1, -1) / W
        zone = (yy >= lo) & (yy <= hi) & (xx >= x0) & (xx <= x1)
        skin = zone & (mask == BODY_SKIN)
        cloth = zone & ((mask == CLOTHES) | (mask == OTHER))
        denom = skin.sum() + cloth.sum()
        return float(skin.sum() / denom) if denom > 500 else 0.0

    r_sh = ratio(sh_y - 0.05, sh_y + 0.06)
    r_be = ratio(hip_y, hip_y + 0.35 * (hip_y - sh_y))
    r_le = ratio(hip_y, knee_y)
    return {'cover': cover, 'bh': round(bh, 3), 'bw': round(bw, 3), 'pose': b is not None,
            'shoulder': round(r_sh, 3), 'belly': round(r_be, 3), 'leg': round(r_le, 3),
            'skin_px': int((mask == BODY_SKIN).sum()), 'body_px': int(body.sum())}

def main(src, min_bh=0.45):
    rows = json.load(open(src))
    out = []
    for r in rows:
        img = r.get('img')
        if not img or not os.path.exists(img): continue
        try:
            a = analyze(img)
        except Exception as e:
            print('ERR', r['web_rid'], str(e)[:60]); continue
        if not a: continue
        r.update(a); out.append(r)
        print(f"{r['web_rid']} {a['cover']} sh={a['shoulder']} be={a['belly']} le={a['leg']}", flush=True)
    json.dump(out, open('exposure_v2.json', 'w'), ensure_ascii=False, indent=1)
    print('done', len(out))

if __name__ == '__main__':
    import os
    MIN_BH = float(os.environ.get('MIN_BH','0.45'))
    main(sys.argv[1])
