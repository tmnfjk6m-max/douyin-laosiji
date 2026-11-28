import base64
import io
import json
import os
from datetime import datetime

BASE = os.path.expanduser('~/DoubaoWork/douyin-laosiji')
top = json.load(open(os.path.join(BASE, 'run/l2_top100_v1.json'), encoding='utf-8'))
FR = os.path.join(BASE, 'run/l2_review_frames')

try:
    from PIL import Image
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False


def data_uri(rid, n):
    p = os.path.join(FR, '%s_%d.jpg' % (rid, n))
    if not os.path.exists(p):
        return ''
    raw = open(p, 'rb').read()
    if HAVE_PIL:
        try:
            im = Image.open(p).convert('RGB')
            w = 420
            h = int(im.height * w / im.width)
            im = im.resize((w, h), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, 'JPEG', quality=62, optimize=True)
            raw = buf.getvalue()
        except Exception:
            pass
    return 'data:image/jpeg;base64,' + base64.b64encode(raw).decode()


TIER = {'A': ('#16a34a', 'A 級 · 過 L2 門檻'), 'B': ('#ca8a04', 'B 級 · 雙部位持續'), 'C': ('#dc2626', 'C 級 · 待人工複核')}


def card(r):
    if r['tier'] == 'C' and r['l2_score'] <= 0:
        color, label = '#4b5563', 'C 級 · 無露膚訊號'
    else:
        color, label = TIER[r['tier']]
    imgs = ''.join('<img src="%s">' % data_uri(r['web_rid'], n) for n in (1, 2, 3))
    pf = ' / '.join('肩%.2f 腹%.2f 腿%.2f' % (f['sh'], f['be'], f['le']) for f in r['per_frame'])
    return """
    <div class="card tier{r}">
      <div class="hd"><span class="rank">#{rk}</span>
        <span class="badge" style="background:{c}">{lb}</span>
        <span class="score">L2 {sc:.2f}</span></div>
      <div class="imgs">{im}</div>
      <div class="meta"><strong>{ti}</strong><br>
        <span class="dim">@{ni}　rid {rid}　在線 {uc}</span></div>
      <div class="nums">中位 肩 {sh:.2f}｜腹 {be:.2f}｜腿 {le:.2f}　持續 肩 {fs}/3 腹 {fb}/3 腿 {fl}/3　腿峰值 {lp:.2f}</div>
      <div class="pf">逐幀：{pf}</div>
      <div class="act"><a href="https://live.douyin.com/{rid}" target="_blank">開啟直播間</a></div>
    </div>""".format(r=r['tier'], rk=r['rank'], c=color, lb=label, sc=r['l2_score'], im=imgs,
                     ti=r['title'] or '（無標題）', ni=r['nickname'] or '—', rid=r['web_rid'],
                     uc=r.get('user_count_str') or '—', sh=r['sh'], be=r['be'], le=r['le'],
                     fs=r['fs'], fb=r['fb'], fl=r['fl'], lp=r['leg_peak'], pf=pf)


HEAD = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>抖音直播間 · L2 審查清單（前 100 間）</title>
<style>
body{background:#0f1115;color:#e6e6e6;font-family:-apple-system,"PingFang TC",sans-serif;margin:0;padding:24px}
h1{font-size:20px;margin:0 0 8px}
.sub{color:#9aa0a6;font-size:13px;margin-bottom:16px;line-height:1.8}
.sub b{color:#e6e6e6}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
.card{background:#171a21;border-radius:12px;padding:12px;border-left:4px solid #333}
.tierA{border-left-color:#16a34a}.tierB{border-left-color:#ca8a04}.tierC{border-left-color:#dc2626}
.hd{display:flex;align-items:center;gap:8px;font-size:12px;margin-bottom:8px}
.rank{color:#9aa0a6}.badge{color:#fff;padding:2px 8px;border-radius:9px;font-size:11px}
.score{margin-left:auto;font-weight:600;color:#f0c24b}
.imgs{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin-bottom:8px}
.imgs img{width:100%;height:96px;object-fit:cover;border-radius:6px;background:#000}
.meta{font-size:13px;line-height:1.5}.dim{color:#9aa0a6;font-size:11px}
.nums,.pf{font-size:11px;color:#c9ccd1;margin-top:6px;line-height:1.6}
.act{margin-top:8px}.act a{color:#7cc4ff;font-size:12px;text-decoration:none}
.sec{font-size:15px;font-weight:600;color:#f0c24b;margin:22px 0 10px;padding-left:8px;border-left:3px solid #f0c24b}
</style></head><body>
"""

stats = {k: sum(1 for r in top if r['tier'] == k) for k in ('A', 'B', 'C')}
pos = sum(1 for r in top if r['l2_score'] > 0)

HEAD += '<h1>抖音直播間 · L2 審查清單（前 100 間）</h1>'
HEAD += ('<div class="sub">產生時間 %s　｜　來源：網頁池 1000 間（840 間有幀可評，6 幀/間）<br>'
         'L2 規則：每部位取 3 幀中位（≥0.95 飽和記 0），<b>≥2/3 幀達 TH(0.30) 才算持續</b>；'
         'A＝最高中位部位 ≥0.40 且持續 ≥2 幀；B＝兩部位中位 ≥0.25 且各持續 ≥2 幀；C＝未過門檻。<br>'
         '本批：<b>A %d 間</b>（全池僅此 12 間達標）、有訊號 %d 間、其餘 %d 間為 0 分補位。</div>') % (
    datetime.now().strftime('%Y-%m-%d %H:%M'), stats['A'], pos, 100 - pos)
HEAD += '<div class="grid">'

cut_a = stats['A']
out = os.path.join(BASE, 'run/l2_review_100_v1_selfcontained.html')
with open(out, 'w', encoding='utf-8') as f:
    f.write(HEAD)
    for r in top:
        if r['rank'] == 1:
            f.write('<div class="sec">① A 級 · 已達 L2 門檻（%d 間）</div></div><div class="grid">' % cut_a)
        if r['rank'] == cut_a + 1:
            f.write('</div><div class="sec">② 有訊號待人工複核（%d 間）</div><div class="grid">' % (pos - cut_a))
        if r['rank'] == pos + 1:
            f.write('</div><div class="sec">③ 補位（0 分 · 無露膚訊號，可忽略或抽查）（%d 間）</div><div class="grid">' % (100 - pos))
        f.write(card(r))
    f.write('</div></body></html>')
print('out', out, round(os.path.getsize(out) / 1048576, 1), 'MB pil=', HAVE_PIL)
