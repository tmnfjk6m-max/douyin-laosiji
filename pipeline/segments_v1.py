#!/usr/bin/env python3
"""三段切分 v1：姿態關鍵點定出肩/腹/腿，裁切輸出 + 算裸露比"""
import json, os, sys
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
    min_pose_detection_confidence=0.4, min_pose_presence_confidence=0.4))

BG, HAIR, SKIN, FACE, CLOTH, OTHER = 0, 1, 2, 3, 4, 5
L_SH, R_SH, L_HIP, R_HIP, L_KN, R_KN = 11, 12, 23, 24, 25, 26

def region_boxes(lm, W, H):
    def pt(i): return np.array([lm[i].x * W, lm[i].y * H]), lm[i].visibility
    lsh, vl = pt(L_SH); rsh, vr = pt(R_SH)
    lhp, vhl = pt(L_HIP); rhp, vhr = pt(R_HIP)
    if min(vl, vr) < 0.35 or min(vhl, vhr) < 0.35:
        return None
    T = np.linalg.norm(((lhp + rhp) / 2) - ((lsh + rsh) / 2))     # 肩髖距
    sh_y = min(lsh[1], rsh[1]); hip_y = max(lhp[1], rhp[1])
    sx = sorted([lsh[0], rsh[0]]); hx = sorted([lhp[0], rhp[0]])
    knee_y = None
    if min(lm[L_KN].visibility, lm[R_KN].visibility) > 0.35:
        knee_y = max(lm[L_KN].y * H, lm[R_KN].y * H)
    knee_ok = knee_y is not None and knee_y > hip_y + 0.15 * T
    if not knee_ok: knee_y = hip_y + 1.9 * T
    # 肩段：肩線稍上到下方 0.10T，x 限在兩肩點之間（排除手臂）
    span = sx[1] - sx[0]
    sh = [(sx[0], sh_y - 0.005 * T, sx[0] + 0.38 * span, sh_y + 0.10 * T),
          (sx[1] - 0.38 * span, sh_y - 0.005 * T, sx[1], sh_y + 0.10 * T)]
    # 腹段：髖上方 0.30T 到髖，x 限在兩髖點之間
    be = (hx[0], hip_y - 0.30 * T, hx[1], hip_y + 0.02 * T)
    # 腿段：髖到膝，x 取髖外擴 10%
    lw = (hx[1] - hx[0]) * 0.10
    le = (hx[0] - lw, hip_y, hx[1] + lw, knee_y)
    out = {'shoulder': sh, 'belly': be}
    if knee_ok: out['leg'] = le
    return out

def score(mask, box, W, H):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = max(0, min(x0, x1)), min(W, max(x0, x1))
    y0, y1 = max(0, min(y0, y1)), min(H, max(y0, y1))
    if x1 - x0 < 6 or y1 - y0 < 6: return 0.0, 0
    m = mask[y0:y1, x0:x1]
    skin = int((m == SKIN).sum()); cloth = int(((m == CLOTH) | (m == OTHER)).sum())
    if skin + cloth < 80: return 0.0, 0
    return round(skin / (skin + cloth), 3), skin + cloth

def analyze(path, outdir, rid=None):
    bgr = cv2.imread(path)
    if bgr is None: return None
    H, W = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    mask = SEG.segment(img).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    res = POSE.detect(img)
    if not res.pose_landmarks: return {'ok': False, 'why': 'no_pose'}
    lm = res.pose_landmarks[0]
    boxes = region_boxes(lm, W, H)
    T_px = np.hypot((lm[L_HIP].x - lm[L_SH].x) * W, (lm[L_HIP].y - lm[L_SH].y) * H)
    boxes_meta = (T_px, 0.0)
    if not boxes: return {'ok': False, 'why': 'torso_not_visible'}

    rid = rid or os.path.basename(path)[:-4]
    os.makedirs(outdir, exist_ok=True)
    shm = ((lsh_y := lm[L_SH].y) + lm[R_SH].y) / 2
    out = {'ok': True, 'web_rid': rid, 'w': W, 'h': H,
           'torso': float(np.hypot(boxes_meta[0], boxes_meta[1]))}
    colors = {'shoulder': (60, 200, 60), 'belly': (60, 160, 255), 'leg': (255, 120, 60)}
    ann = bgr.copy()
    for k, box in boxes.items():
        if isinstance(box, list):
            vals = [score(mask, b, W, H)[0] for b in box]
            r = round(max(vals), 3)
            out[k] = r
            for j, b in enumerate(box):
                x0, y0, x1, y1 = [int(round(v)) for v in b]
                x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
                if x1 - x0 > 5 and y1 - y0 > 5:
                    cv2.imwrite(f'{outdir}/{rid}_{k}{j}.jpg', bgr[y0:y1, x0:x1])
                cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
            cv2.putText(ann, f'{k} {r:.2f}', (int(box[0][0]) + 4, max(14, int(box[0][1]) - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, colors[k], 1)
            continue
        r, n = score(mask, box, W, H)
        out[k] = r
        x0, y0, x1, y1 = [int(round(v)) for v in box]
        x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
        if x1 - x0 > 5 and y1 - y0 > 5:
            crop = bgr[y0:y1, x0:x1]
            cv2.imwrite(f'{outdir}/{rid}_{k}.jpg', crop)
        cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
        cv2.putText(ann, f'{k} {r:.2f}', (x0 + 4, max(14, y0 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, colors[k], 1)
    cv2.imwrite(f'{outdir}/{rid}_ann.jpg', ann)
    return out

def main(src, limit):
    rows = json.load(open(src))[:limit]
    res = []
    for r in rows:
        p = f'frames2/{r["web_rid"]}.jpg'
        if not os.path.exists(p): continue
        a = analyze(p, 'segments')
        if a: a['nickname'] = r.get('nickname'); res.append(a)
    json.dump(res, open('segments_v1.json', 'w'), ensure_ascii=False, indent=1)
    ok = [x for x in res if x.get('ok')]
    print('analyzed', len(res), 'ok', len(ok), 'fail', [x.get('why') for x in res if not x.get('ok')])
    for x in ok[:10]:
        print(x['web_rid'], 'sh', x['shoulder'], 'be', x['belly'], 'le', x.get('leg'))

if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]))
