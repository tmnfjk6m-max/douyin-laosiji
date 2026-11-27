#!/usr/bin/env python3
"""用 macOS Vision 判斷封面是否為「單人、正面對鏡頭」（v1）"""
import json, sys, os
import Quartz, Vision
from Foundation import NSURL

def load_cgimage(path):
    url = NSURL.fileURLWithPath_(os.path.abspath(path))
    src = Quartz.CGImageSourceCreateWithURL(url, None)
    if src is None: return None
    return Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)

def detect(cg):
    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
    # 人體（整個人）
    hr = Vision.VNDetectHumanRectanglesRequest.alloc().init()
    fr = Vision.VNDetectFaceRectanglesRequest.alloc().init()
    ok1 = handler.performRequests_error_([hr], None)[0]
    humans = hr.results() or [] if ok1 else []
    ok2 = handler.performRequests_error_([fr], None)[0]
    faces = fr.results() or [] if ok2 else []
    return humans, faces

def main(path):
    rows = json.load(open(path))
    out = []
    for r in rows:
        img = r.get('img')
        rec = {'web_rid': r['web_rid'], 'nickname': r.get('nickname_real') or r.get('nickname'),
               'online': r.get('online'), 'img': img,
               'humans': None, 'faces': None, 'face_w': None, 'face_cy': None, 'verdict': 'no_img'}
        if img and os.path.exists(img):
            cg = load_cgimage(img)
            if cg is not None:
                humans, faces = detect(cg)
                rec['humans'] = len(humans); rec['faces'] = len(faces)
                if faces:
                    b = faces[0].boundingBox()
                    rec['face_w'] = round(b.size.width, 3)
                    rec['face_cy'] = round(b.origin.y + b.size.height / 2, 3)
                if rec['humans'] == 1 and rec['faces'] == 1 and (rec['face_w'] or 0) >= 0.12:
                    rec['verdict'] = 'single'
                elif rec['humans'] == 0 and rec['faces'] == 1 and (rec['face_w'] or 0) >= 0.12:
                    rec['verdict'] = 'face_only'
                else:
                    rec['verdict'] = 'reject'
        out.append(rec)
        print(f"{rec['web_rid']} h={rec['humans']} f={rec['faces']} w={rec['face_w']} -> {rec['verdict']}", flush=True)
    json.dump(out, open('detect_v1.json', 'w'), ensure_ascii=False, indent=1)
    import collections
    print(collections.Counter(x['verdict'] for x in out))

if __name__ == '__main__':
    main(sys.argv[1])
