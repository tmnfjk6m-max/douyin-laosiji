#!/usr/bin/env python3
"""三段切分 v2：姿態失敗時，用人物 ROI 放大重試（提升小人物/跳舞房的可判率）"""
import os
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision

SEG = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=mpp.BaseOptions(model_asset_path='models/selfie_multiclass.tflite'),
    output_category_mask=True, running_mode=vision.RunningMode.IMAGE))
POSE = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
    base_options=mpp.BaseOptions(model_asset_path='models/pose_full.task'),
    running_mode=vision.RunningMode.IMAGE, num_poses=1,
    min_pose_detection_confidence=0.3, min_pose_presence_confidence=0.3))

BG, HAIR, SKIN, FACE, CLOTH, OTHER = 0, 1, 2, 3, 4, 5
L_SH, R_SH, L_HIP, R_HIP, L_KN, R_KN = 11, 12, 23, 24, 25, 26

def landmarks(rgb, mask, W, H):
    """回傳 (lm_list, retried)；lm 座標為原圖正規化"""
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    res = POSE.detect(img)
    if res.pose_landmarks:
        return [(l.x, l.y, l.visibility) for l in res.pose_landmarks[0]], False
    body = (mask != BG) & (mask != HAIR)
    if body.sum() < 0.002 * W * H: return None, False
    ys, xs = np.where(body)
    pad_x = int(0.25 * (xs.max() - xs.min())) + 4
    pad_y = int(0.15 * (ys.max() - ys.min())) + 4
    x0, x1 = max(0, xs.min() - pad_x), min(W, xs.max() + pad_x)
    y0, y1 = max(0, ys.min() - pad_y), min(H, ys.max() + pad_y)
    crop = rgb[y0:y1, x0:x1]
    if crop.size == 0: return None, False
    s = 640 / max(crop.shape[0], crop.shape[1])
    crop = cv2.resize(crop, (int(crop.shape[1] * s), int(crop.shape[0] * s))
                      if s > 1 else (crop.shape[1], crop.shape[0]))
    res2 = POSE.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
    if not res2.pose_landmarks: return None, True
    cw, ch = x1 - x0, y1 - y0
    return [((x0 + l.x * cw) / W, (y0 + l.y * ch) / H, l.visibility)
            for l in res2.pose_landmarks[0]], True

def region_boxes(lm, W, H):
    def p(i): return np.array([lm[i][0] * W, lm[i][1] * H]), lm[i][2]
    lsh, vl = p(L_SH); rsh, vr = p(R_SH)
    lhp, vhl = p(L_HIP); rhp, vhr = p(R_HIP)
    if min(vl, vr) < 0.30 or min(vhl, vhr) < 0.30: return None
    T = np.linalg.norm(((lhp + rhp) / 2) - ((lsh + rsh) / 2)) + 1e-6
    sh_y = min(lsh[1], rsh[1]); hip_y = max(lhp[1], rhp[1])
    sx = sorted([lsh[0], rsh[0]]); hx = sorted([lhp[0], rhp[0]])
    span = sx[1] - sx[0]
    knee_y = max(lm[L_KN][1] * H, lm[R_KN][1] * H)
    knee_ok = min(lm[L_KN][2], lm[R_KN][2]) > 0.30 and knee_y > hip_y + 0.15 * T
    sh = [(sx[0], sh_y - 0.005 * T, sx[0] + 0.38 * span, sh_y + 0.10 * T),
          (sx[1] - 0.38 * span, sh_y - 0.005 * T, sx[1], sh_y + 0.10 * T)]
    be = (hx[0], hip_y - 0.30 * T, hx[1], hip_y + 0.02 * T)
    le = (hx[0] - 0.1 * (hx[1] - hx[0]), hip_y, hx[1] + 0.1 * (hx[1] - hx[0]), knee_y)
    out = {'shoulder': sh, 'belly': be}
    if knee_ok: out['leg'] = le
    return out, T

def save_crop(bgr, box, path):
    H, W = bgr.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = sorted([x0, x1]); y0, y1 = sorted([y0, y1])
    x0, x1 = max(0, x0), min(W, x1); y0, y1 = max(0, y0), min(H, y1)
    if x1 - x0 < 6 or y1 - y0 < 6: return
    crop = bgr[y0:y1, x0:x1]
    if crop.size: cv2.imwrite(path, crop)

def score(mask, box, W, H):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = max(0, min(x0, x1)), min(W, max(x0, x1))
    y0, y1 = max(0, min(y0, y1)), min(H, max(y0, y1))
    if x1 - x0 < 6 or y1 - y0 < 6: return 0.0
    m = mask[y0:y1, x0:x1]
    skin = int((m == SKIN).sum()); cloth = int(((m == CLOTH) | (m == OTHER)).sum())
    if skin + cloth < 80: return 0.0
    return round(skin / (skin + cloth), 3)

def analyze(path, outdir, rid=None):
    bgr = cv2.imread(path)
    if bgr is None: return None
    H, W = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    mask = SEG.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    lm, retried = landmarks(rgb, mask, W, H)
    if lm is None: return {'ok': False, 'why': 'no_pose'}
    r = region_boxes(lm, W, H)
    if not r: return {'ok': False, 'why': 'torso_not_visible'}
    boxes, T = r
    rid = rid or os.path.basename(path)[:-4]
    os.makedirs(outdir, exist_ok=True)
    out = {'ok': True, 'web_rid': rid, 'torso': float(T), 'retried': retried}
    # ── T1 構圖指標（不涉及身體部位評分）──
    def inside(i, lo=0.02, hi=0.98):
        x, y, v = lm[i]
        return lo <= x <= hi and lo <= y <= hi
    out['frame_ok'] = round(sum(inside(i) for i in (0, 11, 12, 23, 24, 25, 26)) / 7, 3)
    mid = (lm[11][0] + lm[12][0]) / 2
    out['front'] = round(max(0.0, min(1.0, 1 - abs(lm[0][0] - mid) / 0.12)), 3)
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    cen = g[int(H * .25):int(H * .75), int(W * .3):int(W * .7)]
    m, sd = float(cen.mean()), float(cen.std())
    out['light'] = round(max(0.0, 1 - abs(m - 140) / 120) * max(0.0, 1 - max(0, sd - 45) / 90), 3)
    colors = {'shoulder': (60, 200, 60), 'belly': (60, 160, 255), 'leg': (255, 120, 60)}
    ann = bgr.copy()
    for k, box in boxes.items():
        if isinstance(box, list):
            vals = [score(mask, b, W, H) for b in box]
            out[k] = round(max(vals), 3)
            for j, b in enumerate(box):
                x0, y0, x1, y1 = [int(round(v)) for v in b]
                x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
                save_crop(bgr, b, f'{outdir}/{rid}_{k}{j}.jpg')
                cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
        else:
            out[k] = score(mask, box, W, H)
            x0, y0, x1, y1 = [int(round(v)) for v in box]
            x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
            save_crop(bgr, box, f'{outdir}/{rid}_{k}.jpg')
            cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
    cv2.imwrite(f'{outdir}/{rid}_ann.jpg', ann)
    return out
