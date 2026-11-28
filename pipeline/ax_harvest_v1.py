# 直播間 AX 採樣輔助（在 gcu Python session 內 exec 執行）
import time
import re
import json
import os

RID = re.compile(r'live\.douyin\.com/(\d{6,})')
N1 = re.compile(r'link Description: (.+?)头像 直播中, Value: live\.douyin\.com/(\d{6,})')
N2 = re.compile(r'link Description: (.+?) @(.+?) [\d.]+, Value: live\.douyin\.com/(\d{6,})')
STORE = os.path.expanduser('~/DoubaoWork/douyin-laosiji/run/app_rooms_v1.json')


def load_store():
    if os.path.exists(STORE):
        return json.load(open(STORE))
    return {}


def save_store(d):
    json.dump(d, open(STORE, 'w'), ensure_ascii=False)


def full(app):
    return app.get_state(emit=False, disable_diffing=True)['state']


def harvest(s, d, src):
    """回傳新增加的房間數"""
    before = len(d)
    for t, rid in N1.findall(s):
        d.setdefault(rid, {'rid': rid})
        d[rid].setdefault('title', t)
        d[rid]['src'] = src
    for t, anc, rid in N2.findall(s):
        d.setdefault(rid, {'rid': rid})
        d[rid].setdefault('title', t)
        d[rid].setdefault('anchor', anc)
        d[rid]['src'] = src
    for rid in RID.findall(s):
        d.setdefault(rid, {'rid': rid})
        d[rid]['src'] = src
    return len(d) - before


CAT = re.compile(r'^\s*(\d+) link Description: (.+?), Value: live\.douyin\.com/categorynew/4_1(\d\d)')


def cat_idx(app, name):
    s = full(app)
    for idx, nm, code in CAT.findall(s):
        if nm.strip() == name:
            return int(idx), code
    return None, None


def goto_cat(app, name):
    idx, code = cat_idx(app, name)
    if idx is None:
        return False, None
    app.click(idx)
    time.sleep(2.0)
    return True, code


def batch(app, grid_idx, scrolls=8, dist=2, src='all', pause=1.0):
    d = load_store()
    new = harvest(full(app), d, src)
    for i in range(scrolls):
        app.scroll(grid_idx, 'down', distance=dist)
        time.sleep(pause)
        new += harvest(full(app), d, src)
    save_store(d)
    return len(d), new, sum(1 for v in d.values() if v.get('title'))
