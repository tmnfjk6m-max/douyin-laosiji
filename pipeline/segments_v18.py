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
    """v3：髖關節不可見時改用「半身模式」，以肩寬推估軀幹長度；肩段維持左右各一框。"""
    def p(i): return np.array([lm[i][0] * W, lm[i][1] * H]), lm[i][2]
    lsh, vl = p(L_SH); rsh, vr = p(R_SH)
    if min(vl, vr) < 0.25: return None
    # v11 人形闸：手里拿粉色物体（蛇/气球/商品）时，pose 会把"手"当肩，肩宽极窄
    key = [0, 2, 5, 7, 8, 9, 10, 11, 12, 23, 24]
    vis_n = sum(1 for i in key if lm[i][2] >= 0.40)
    span_chk = abs(lsh[0] - rsh[0])
    if vis_n < 6 or span_chk < 0.10 * W:
        return None
    lhp, vhl = p(L_HIP); rhp, vhr = p(R_HIP)
    sx = sorted([lsh[0], rsh[0]]); span = max(6.0, sx[1] - sx[0])
    sh_y = min(lsh[1], rsh[1])
    hips_ok = min(vhl, vhr) >= 0.30 and max(lhp[1], rhp[1]) > sh_y + 0.18 * span
    if hips_ok:
        hip_y = max(lhp[1], rhp[1])
        T = float(np.linalg.norm(((lhp + rhp) / 2) - ((lsh + rsh) / 2))) + 1e-6
        hx = sorted([lhp[0], rhp[0]])
    else:
        T = 1.15 * span
        hip_y = sh_y + T
        hx = [sx[0] + 0.10 * span, sx[1] - 0.10 * span]
    knee_y = max(lm[L_KN][1] * H, lm[R_KN][1] * H)
    knee_ok = min(lm[L_KN][2], lm[R_KN][2]) > 0.30 and knee_y > hip_y + 0.15 * T
    # v4 露肩优化：改為「鎖骨帶」窄框（0.30 span / −0.01T~+0.07T），避開手臂與頸側
    # v4 露肩：鎖骨帶必須內縮（離肩峰 0.08~0.34 span），否則手舉起時整個框會落在裸臂上
    sh = [(sx[0] + 0.08 * span, sh_y - 0.005 * T, sx[0] + 0.34 * span, sh_y + 0.06 * T),
          (sx[1] - 0.34 * span, sh_y - 0.005 * T, sx[1] - 0.08 * span, sh_y + 0.06 * T)]
    if hips_ok:
        be = (hx[0], hip_y - 0.30 * T, hx[1], hip_y + 0.02 * T)
    else:  # 半身模式：取鎖骨下至胸段（畫面內唯一可量測的裸膚帶）
        cx = (sx[0] + sx[1]) / 2.0
        be = (cx - 0.26 * span, sh_y + 0.10 * T, cx + 0.26 * span, sh_y + 0.50 * T)
    # v6 腿段优化：改左右两框（各占半侧大腿），避免單框落在兩腿間縫隙/牆面
    cxh = (hx[0] + hx[1]) / 2.0
    wx = 0.12 * (hx[1] - hx[0])   # v10：向外擴 0.12 髖寬（裙擺把髖點壓窄，原框只框到腿的一小段）
    le = [(hx[0] - wx, hip_y, cxh, knee_y), (cxh, hip_y, hx[1] + wx, knee_y)]
    # v10：小腿帶（膝→踝），補足「大腿被裙遮、小腿全露」的構圖
    l_an, r_an = lm[27], lm[28]
    ankle_y = max(l_an[1] * H, r_an[1] * H)
    ankle_ok = min(l_an[2], r_an[2]) > 0.30 and ankle_y > knee_y + 0.10 * T
    out = {'shoulder': sh, 'belly': be}
    if ankle_ok:
        out['shin'] = [(hx[0], knee_y, cxh, ankle_y), (cxh, knee_y, hx[1], ankle_y)]
    if knee_ok:
        out['leg'] = le
    else:  # v4 腿段優化：膝不可見時退而量「大腿帶」（髖下 0.05T~0.45T）
        if hips_ok:
            out['thigh'] = (hx[0], hip_y + 0.05 * T, hx[1], hip_y + 0.45 * T)
    return out, T

def save_crop(bgr, box, path):
    H, W = bgr.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = sorted([x0, x1]); y0, y1 = sorted([y0, y1])
    x0, x1 = max(0, x0), min(W, x1); y0, y1 = max(0, y0), min(H, y1)
    if x1 - x0 < 6 or y1 - y0 < 6: return
    crop = bgr[y0:y1, x0:x1]
    if crop.size: cv2.imwrite(path, crop)

def color_mask(bgr):
    """v17 膚色校驗：YCrCb 窄域 + HSV 飽和度/色相下限。
    淺灰/米白牆面（低飽和）與綠藍紫背景（色相跑出膚色帶）都會被排除。"""
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    cr, cb = ycc[:, :, 1], ycc[:, :, 2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s_, v_ = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    hue_ok = (h <= 25) | (h >= 165)
    return ((cr >= 135) & (cr <= 175) & (cb >= 80) & (cb <= 125)
            & (s_ >= 40) & (v_ >= 50) & hue_ok)


def score(skinmap, box, W, H, mask=None):
    """v18：皮膚只用「膚色校驗 ∩ 人體連通」像素，分母回到身體像素（skin+cloth）——
    既有 v17 的去誤判能力，又不會把真露膚壓成 0。"""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = max(0, min(x0, x1)), min(W, max(x0, x1))
    y0, y1 = max(0, min(y0, y1)), min(H, max(y0, y1))
    if x1 - x0 < 6 or y1 - y0 < 6: return 0.0
    ok = int(skinmap[y0:y1, x0:x1].sum())
    if mask is None: return 0.0
    m = mask[y0:y1, x0:x1]
    skin_all = int((m == SKIN).sum()); cloth = int(((m == CLOTH) | (m == OTHER)).sum())
    if skin_all + cloth < 80: return 0.0
    return round(ok / (skin_all + cloth), 3)

def analyze(path, outdir, rid=None):
    bgr = cv2.imread(path)
    if bgr is None: return None
    H, W = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    mask = SEG.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).category_mask.numpy_view()
    if mask.ndim == 3: mask = mask.squeeze(-1)
    colok = color_mask(bgr)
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
    colors = {'shoulder': (60, 200, 60), 'belly': (60, 160, 255), 'leg': (255, 120, 60), 'thigh': (200, 120, 255), 'shin': (120, 255, 200)}
    ann = bgr.copy()
    # v4 露肩：扣掉手臂多邊形（肩-肘-腕），避免手舉起時裸臂被算成鎖骨
    arm = np.zeros(mask.shape, np.uint8)
    for _a, _b, _c in ((11, 13, 15), (12, 14, 16)):
        if min(lm[_a][2], lm[_b][2]) > 0.3:
            poly = np.array([[int(lm[_a][0] * W), int(lm[_a][1] * H)],
                             [int(lm[_b][0] * W), int(lm[_b][1] * H)],
                             [int(lm[_c][0] * W), int(lm[_c][1] * H)]], np.int32)
            cv2.fillPoly(arm, [poly], 255)
    arm = cv2.dilate(arm, np.ones((19, 19), np.uint8))
    mask_sh = mask.copy(); mask_sh[arm > 0] = 0
    # v12：腹段也扣手臂（坐姿/抱膝时手臂正好压在腹部框上，会把「手臂」算成「露肚」）
    mask_be = mask.copy(); mask_be[arm > 0] = 0
    # v13：腹段再扣「腿區」（髋位估算偏低时，腹框会落到大腿上，把腿当肚子）
    for _k in ('leg', 'thigh', 'shin'):
        _b = out_boxes.get(_k) if 'out_boxes' in dir() else boxes.get(_k)
        if not _b:
            continue
        for _bx in (_b if isinstance(_b, list) else [_b]):
            _x0, _y0, _x1, _y1 = [int(round(v)) for v in _bx]
            _x0, _x1 = sorted([max(0, _x0), min(W, _x1)]); _y0, _y1 = sorted([max(0, _y0), min(H, _y1)])
            mask_be[_y0:_y1, _x0:_x1] = 0
    # v17 可信皮膚圖：膚色校驗 ∩ 人體最大連通塊（牆面孤立色塊不與人連通，直接剔除）
    body = ((mask == SKIN) | (mask == FACE) | (mask == CLOTH)).astype(np.uint8)
    nlab, lab, stats, _ = cv2.connectedComponentsWithStats(body, 8)
    skinmap = (mask == SKIN) & colok
    if nlab > 1:
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        skinmap = skinmap & (lab == big)
    skin_sh = skinmap.copy(); skin_sh[arm > 0] = False
    skin_be = skinmap.copy()
    for k, box in boxes.items():
        mk = skin_sh if k == 'shoulder' else (skin_be if k in ('belly', 'thigh') else skinmap)
        if isinstance(box, list):
            vals = [score(mk, b, W, H, mask) for b in box]
            out[k] = round(max(vals), 3)
            for j, b in enumerate(box):
                x0, y0, x1, y1 = [int(round(v)) for v in b]
                x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
                save_crop(bgr, b, f'{outdir}/{rid}_{k}{j}.jpg')
                cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
        else:
            out[k] = score(mk, box, W, H, mask)
            x0, y0, x1, y1 = [int(round(v)) for v in box]
            x0, x1 = sorted([max(0, x0), min(W - 1, x1)]); y0, y1 = sorted([max(0, y0), min(H - 1, y1)])
            save_crop(bgr, box, f'{outdir}/{rid}_{k}.jpg')
            cv2.rectangle(ann, (x0, y0), (x1, y1), colors[k], 2)
    # v14 硬约束（使用者 2026-11-27 定）：
    #   1) 肩/腹/腿 任一為 0 → 直接淘汰（不得以 tier 變通）
    #   2) 三段同時等於 1.0（飽和）→ 直接淘汰（多半是粉色物件/牆面/手臂誤判）
    sh_, be_ = round(out.get('shoulder', 0), 3), round(out.get('belly', 0), 3)
    lg_ = round(max(out.get('leg', 0), out.get('shin', 0)), 3)
    if sh_ <= 0 or be_ <= 0 or lg_ <= 0:
        out['tier'] = 'none'
        out['reject'] = 'zero_seg'
    elif max(sh_, be_, lg_) >= 0.95:
        out['tier'] = 'none'
        out['reject'] = 'saturated_seg'
    else:
        out['tier'] = 'full'
        out['reject'] = None
    # v15（使用者 2026-11-27）：T1 构图权重降到 1%，排序几乎只看三段露膚
    t1_ = 0.4 * (out.get('frame_ok') or 0) + 0.35 * (out.get('front') or 0) + 0.25 * (out.get('light') or 0)
    out['t1'] = round(t1_, 3)
    out['rank'] = round(0.99 * max(sh_, be_, lg_) + 0.01 * t1_, 4)
    cv2.imwrite(f'{outdir}/{rid}_ann.jpg', ann)
    return out
