#!/usr/bin/env python3
"""露膚度判定 v1：用 Vision 人體姿態定出肩/腹/腿三段，再用膚色遮罩算裸露比例"""
import json, os, sys
import Quartz, Vision
from Foundation import NSURL

W = H = 160

def load_cgimage(path):
    src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(os.path.abspath(path)), None)
    return Quartz.CGImageSourceCreateImageAtIndex(src, 0, None) if src else None

def pixels(cg):
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    ctx = Quartz.CGBitmapContextCreate(None, W, H, 8, W * 4, cs,
                                       Quartz.kCGImageAlphaPremultipliedLast)
    Quartz.CGContextDrawImage(ctx, Quartz.CGRectMake(0, 0, W, H), cg)
    buf = Quartz.CGBitmapContextGetData(ctx)
    return bytes(buf.as_buffer(W * H * 4)) if buf else None

def is_skin(r, g, b):
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return 60 <= y <= 235 and 77 <= cb <= 133 and 133 <= cr <= 180

def analyze(path):
    cg = load_cgimage(path)
    if cg is None: return None
    px = pixels(cg)
    if px is None: return None
    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
    face_req = Vision.VNDetectFaceRectanglesRequest.alloc().init()
    pose_req = Vision.VNDetectHumanBodyPoseRequest.alloc().init()
    handler.performRequests_error_([face_req, pose_req], None)
    faces = face_req.results() or []
    poses = pose_req.results() or []
    face = None
    if faces:
        b = faces[0].boundingBox()
        face = (b.origin.x, b.origin.y, b.size.width, b.size.height)

    # 取姿態關節（若失敗則用臉部推估）
    joints = {}
    if poses:
        obs = poses[0]
        for grp in (Vision.VNHumanBodyPoseObservationJointsGroupNameAll,):
            pts = obs.recognizedPointsForJointsGroupName_error_(grp, None)[0] or {}
            for k, v in pts.items():
                joints[str(k)] = (v.location().x, v.location().y, v.confidence())

    def jy(name):
        for k, v in joints.items():
            if name.lower() in k.lower() and v[2] > 0.2:
                return v[1]
        return None

    ny = jy('neck'); lsh = jy('leftShoulder'); rsh = jy('rightShoulder')
    lh = jy('leftHip'); rh = jy('rightHip')
    lk = jy('leftKnee'); rk = jy('rightKnee')

    sh_y = min([v for v in (lsh, rsh) if v is not None], default=None)
    hip_y = max([v for v in (lh, rh) if v is not None], default=None)
    knee_y = max([v for v in (lk, rk) if v is not None], default=None)

    if face is None:
        return None
    fx, fy, fw, fh = face
    cx = fx + fw / 2

    if sh_y is None:
        sh_y = fy - 0.02          # 下巴略下
    if hip_y is None:
        hip_y = max(0.02, sh_y - 0.42)
    if knee_y is None:
        knee_y = max(0.0, hip_y - 0.42)

    bands = {
        'shoulder': (sh_y - 0.01, sh_y + 0.09),          # 鎖骨到肩線下緣
        'belly':    (hip_y, hip_y + 0.45 * (sh_y - hip_y)),  # 下腹（腰到髖）
        'leg':      (knee_y, hip_y),                      # 大腿
    }

    # 膚色像素統計（排除臉部橢圓）
    totals = {k: [0, 0] for k in bands}
    for i in range(H * W):
        r, g, b = px[i * 4], px[i * 4 + 1], px[i * 4 + 2]
        x = (i % W + 0.5) / W
        y = (i // W + 0.5) / H
        if abs(x - cx) < fw * 0.62 and abs(y - (fy + fh * 0.45)) < fh * 0.72:
            continue                                       # 臉不計入
        skin = is_skin(r, g, b)
        for k, (lo, hi) in bands.items():
            if lo <= y <= hi and abs(x - cx) < 0.35:
                totals[k][0] += 1
                totals[k][1] += 1 if skin else 0

    out = {'face': face}
    for k, (n, s) in totals.items():
        out[k + '_ratio'] = round(s / n, 3) if n else 0.0
    out['joints_ok'] = bool(poses)
    return out

def main(path):
    rows = json.load(open(path))
    res = []
    for r in rows:
        img = r.get('img')
        if not img or not os.path.exists(img): continue
        a = analyze(img)
        if not a: continue
        r.update(a)
        if not r.get('web_rid'): continue
        res.append(r)
        print(f"{r['web_rid']} sh={a.get('shoulder_ratio')} be={a.get('belly_ratio')} le={a.get('leg_ratio')} pose={a.get('joints_ok')}", flush=True)
    json.dump(res, open('exposure_v1.json', 'w'), ensure_ascii=False, indent=1)
    print('done', len(res))

if __name__ == '__main__':
    main(sys.argv[1])
