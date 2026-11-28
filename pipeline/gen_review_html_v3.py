#!/usr/bin/env python3
"""v3 審核頁：吃任意 hits json（scan_new_v4 輸出），產出自包含審核頁。

用法：
  python3 pipeline/gen_review_html_v3.py --hits run/new_hits_v2.json \
      --out review_audit_v3.html --top 15 [--frames-root /tmp/scan]

輸出：卡片依 mx 由高到低排序，匯出 audit_choice_v3.json
"""
import argparse, base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
import cv2  # noqa: E402

FRAMES_ROOT = '/tmp/scan'


def thumb_b64(path):
    if not path or not os.path.exists(path):
        return ''
    img = cv2.imread(path)
    if img is None:
        return ''
    h, w = img.shape[:2]
    nw = 320
    img = cv2.resize(img, (nw, int(h * nw / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 68])
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode() if ok else ''


def bar(v):
    v = max(0.0, min(1.0, float(v or 0)))
    return f'<div class="bar"><span style="width:{v*100:.0f}%"></span></div>'


def pick_thumb(root, rid):
    d = os.path.join(root, rid)
    if not os.path.isdir(d):
        return ''
    fs = sorted(f for f in os.listdir(d) if f.endswith('.jpg'))
    return os.path.join(d, fs[0]) if fs else ''


def card(r, rank):
    rid = str(r.get('web_rid'))
    img = thumb_b64(pick_thumb(FRAMES_ROOT, rid))
    sh = float(r.get('shoulder', r.get('shoulder_max', 0)) or 0)
    be = float(r.get('belly', r.get('belly_max', 0)) or 0)
    le = float(r.get('leg', r.get('leg_max', 0)) or 0)
    sust = r.get('sustained') or {}
    frames = ' · '.join(f"{x['sh']:.2f}/{x['be']:.2f}/{x['le']:.2f}" for x in (r.get('per_frame') or []))
    mx = float(r.get('mx', 0) or 0)
    t1 = float(r.get('t1', 0) or 0)
    name = (r.get('nickname') or '').replace('"', '&quot;')
    title = (r.get('title') or '').replace('<', '&lt;')
    uc = r.get('user_count_str') or ''
    url = f'https://live.douyin.com/{rid}'
    pic = '<img src="' + img + '" loading="lazy">' if img else '<div class="noimg">無圖</div>'
    return f'''<div class="card" data-rid="{rid}" data-group="cand" data-name="{name}" data-owner="{r.get('owner_id','')}">
  <div class="pic">{pic}</div>
  <div class="meta">
    <div class="name">#{rank} {name} <span class="uc">{uc}</span></div>
    <div class="title">{title}</div>
    <div class="scores">
      <label>肩 {sh:.2f}{bar(sh)}</label>
      <label>腹 {be:.2f}{bar(be)}</label>
      <label>腿 {le:.2f}{bar(le)}</label>
    </div>
    <div class="old">v17：中位 mx {mx:.2f} · 持續 {sust.get("sh",0)}/{sust.get("be",0)}/{sust.get("le",0)}（肩腹腿/3幀）</div>
    <div class="old">幀值 {frames}</div>
    <div class="acts">
      <button class="keep">保留</button>
      <button class="skip">跳過</button>
      <a class="live" href="{url}" target="_blank">開直播頁</a>
    </div>
  </div>
</div>'''


CSS = '''
:root{--bg:#0f1115;--fg:#e8eaf0;--mut:#8b93a7;--ok:#22c55e;--no:#ef4444;--card:#181b22;--line:#262b36}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,"PingFang TC",sans-serif}
header{position:sticky;top:0;z-index:9;background:#0f1115ee;backdrop-filter:blur(8px);padding:14px 20px;border-bottom:1px solid var(--line)}
h1{font-size:17px;margin:0 0 8px}
.stat{color:var(--mut);font-size:13px}
.stat b{color:var(--fg)}
.actions{margin-top:10px;display:flex;gap:10px;flex-wrap:wrap}
button{cursor:pointer;border:1px solid var(--line);background:#222836;color:var(--fg);padding:7px 14px;border-radius:8px;font-size:13px}
button.keep.on{background:var(--ok);border-color:var(--ok);color:#04140a}
button.skip.on{background:var(--no);border-color:var(--no);color:#1a0303}
#export{background:#2563eb;border-color:#2563eb;color:#fff}
.wrap{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;padding:0 20px 40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.card.keep{border-color:var(--ok);box-shadow:0 0 0 1px var(--ok) inset}
.card.skip{border-color:var(--no);opacity:.65}
.pic{background:#0b0d11;aspect-ratio:16/10;display:flex;align-items:center;justify-content:center}
.pic img{width:100%;height:100%;object-fit:cover}
.noimg{color:var(--mut);font-size:12px}
.meta{padding:10px 12px 12px;display:flex;flex-direction:column;gap:6px}
.name{font-weight:600;font-size:15px}
.uc{font-weight:400;color:var(--mut);font-size:12px;margin-left:6px}
.title{color:var(--mut);font-size:12px;min-height:16px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.scores label{display:block;font-size:12px;color:var(--mut);margin-top:4px}
.bar{height:5px;background:#2a3040;border-radius:3px;margin-top:3px;overflow:hidden}
.bar span{display:block;height:100%;background:linear-gradient(90deg,#3b82f6,#8b5cf6)}
.old{font-size:12px;color:var(--mut)}
.acts{display:flex;gap:8px;margin-top:8px;align-items:center}
.live{margin-left:auto;font-size:12px;color:#60a5fa;text-decoration:none}
'''

JS = '''
const chosen = {};
function refresh(){
  let k=0,s=0;
  document.querySelectorAll('.card').forEach(c=>{
    const v = chosen[c.dataset.rid];
    c.classList.toggle('keep', v==='keep');
    c.classList.toggle('skip', v==='skip');
    if(v==='keep')k++; if(v==='skip')s++;
  });
  document.getElementById('cKeep').textContent=k;
  document.getElementById('cSkip').textContent=s;
  document.getElementById('cPend').textContent=document.querySelectorAll('.card').length-k-s;
}
document.querySelectorAll('.card').forEach(c=>{
  const rid=c.dataset.rid;
  c.querySelector('.keep').onclick=()=>{chosen[rid]='keep';refresh()};
  c.querySelector('.skip').onclick=()=>{chosen[rid]='skip';refresh()};
});
document.getElementById('clear').onclick=()=>{for(const k in chosen)delete chosen[k];refresh()};
document.getElementById('export').onclick=()=>{
  const out={exported_at:new Date().toISOString(),source:'review_audit_v3',
    decisions:[],undecided:[]};
  document.querySelectorAll('.card').forEach(c=>{
    const rid=c.dataset.rid,d=chosen[rid];
    const item={rid,owner_id:c.dataset.owner,group:c.dataset.group,name:c.dataset.name,decision:d||'undecided'};
    if(d)out.decisions.push(item); else out.undecided.push(item);
  });
  const blob=new Blob([JSON.stringify(out,null,1)],{type:'application/json'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download='audit_choice_v4.json';a.click();
};
refresh();
'''


def main():
    global FRAMES_ROOT
    ap = argparse.ArgumentParser()
    ap.add_argument('--hits', default='run/new_hits_v2.json')
    ap.add_argument('--out', default='review_audit_v3.html')
    ap.add_argument('--top', type=int, default=15)
    ap.add_argument('--frames-root', default='/tmp/scan')
    a = ap.parse_args()
    FRAMES_ROOT = a.frames_root

    hits = json.load(open(a.hits, encoding='utf-8'))
    hits.sort(key=lambda r: -max(float(r.get('shoulder',0) or 0), float(r.get('belly',0) or 0), float(r.get('leg',0) or 0)))
    hits = hits[: a.top] if a.top else hits

    cards = '\n'.join(card(r, i + 1) for i, r in enumerate(hits))
    n = len(hits)

    html = (
        '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>抖音老司機 · 新增審核 v4（膚色收窄＋持續判準）</title>\n'
        '<style>' + CSS + '</style></head><body>\n'
        '<header>\n'
        '  <h1>抖音老司機 · 新增審核 v4（膚色收窄＋持續判準）（v15 從嚴）</h1>\n'
        f'  <div class="stat">候選 <b id="total">{n}</b> 間｜保留 <b id="cKeep">0</b>｜跳過 <b id="cSkip">0</b>｜未決 <b id="cPend">{n}</b></div>\n'
        '  <div class="actions"><button id="export">匯出 JSON</button><button id="clear">清除全部選擇</button></div>\n'
        '</header>\n'
        f'<div class="wrap">{cards}</div>\n'
        '<script>' + JS + '</script></body></html>\n'
    )
    open(a.out, 'w', encoding='utf-8').write(html)
    print(f'WROTE {a.out} {len(html)/1024:.0f}KB cards={n}')


if __name__ == '__main__':
    main()
