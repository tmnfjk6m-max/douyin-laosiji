import base64
import json
import os
from datetime import datetime

BASE = os.path.expanduser('~/DoubaoWork/douyin-laosiji')
top = json.load(open(os.path.join(BASE, 'run/l2_top100_v1.json'), encoding='utf-8'))
FR = os.path.join(BASE, 'run/l2_review_frames')


def data_uri(rid, n):
    p = os.path.join(FR, '%s_%d.jpg' % (rid, n))
    if not os.path.exists(p):
        return ''
    return 'data:image/jpeg;base64,' + base64.b64encode(open(p, 'rb').read()).decode()


def cls(t):
    return 'tA' if t == 'A' else ('tB' if t == 'B' else 'tC')


def card(r):
    imgs = ''.join('<img src="%s" data-rid="%s" data-n="%d" onclick="zoom(this)">' % (data_uri(r['web_rid'], n), r['web_rid'], n)
                  for n in (1, 2, 3))
    pf = ' '.join('<i>%d 肩%.2f 腹%.2f 腿%.2f</i>' % (i + 1, f['sh'], f['be'], f['le'])
                  for i, f in enumerate(r['per_frame']))
    return f"""
<div class="card {cls(r['tier'])}" data-rid="{r['web_rid']}">
  <div class="hd"><span class="rank">#{r['rank']}</span>
    <span class="badge">{r['tier']} 級</span>
    <span class="score">L2 {r['l2_score']:.2f}</span>
    <span class="ttl">{r['title'] or '（無標題）'}</span>
    <span class="dim">@{r['nickname'] or '—'} · rid {r['web_rid']} · 在線 {r.get('user_count_str') or '—'}</span>
    <a class="open" href="https://live.douyin.com/{r['web_rid']}" target="_blank">開直播間</a></div>
  <div class="imgs">{imgs}</div>
  <div class="foot"><span class="nums">中位 肩 {r['sh']:.2f}｜腹 {r['be']:.2f}｜腿 {r['le']:.2f}　持續 肩 {r['fs']}/3 腹 {r['fb']}/3 腿 {r['fl']}/3　腿峰 {r['leg_peak']:.2f}</span>
    <span class="pf">{pf}</span>
    <span class="btns"><button class="keep" onclick="mark(this,'keep')">✓ 保留</button>
      <button class="drop" onclick="mark(this,'drop')">✕ 剔除</button></span></div>
</div>"""


payload = [{k: v for k, v in r.items() if k != 'imgs'} for r in top]
DATA = json.dumps(payload, ensure_ascii=False)

HEAD = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>抖音直播間 · L2 標註（保留／剔除）</title>
<style>
body{background:#0f1115;color:#e6e6e6;font-family:-apple-system,"PingFang TC",sans-serif;margin:0;padding:0 20px 84px}
h1{font-size:19px;margin:20px 0 6px}
.sub{color:#9aa0a6;font-size:12px;line-height:1.7;margin-bottom:14px}
.sub b{color:#dcdcdc}
.sec{font-size:14px;font-weight:600;color:#f0c24b;margin:18px 0 8px}
.list{display:flex;flex-direction:column;gap:16px}
.card{background:#171a21;border-radius:12px;padding:12px;border-left:4px solid #333}
.tA{border-left-color:#16a34a}.tB{border-left-color:#ca8a04}.tC{border-left-color:#6b7280}
.card.keep{box-shadow:inset 0 0 0 1px #22c55e88}
.card.drop{opacity:.4}
.card.drop .imgs{filter:grayscale(.85)}
.hd{display:flex;align-items:center;gap:10px;font-size:12px;margin-bottom:8px;flex-wrap:wrap}
.rank{color:#9aa0a6}.badge{padding:1px 7px;border-radius:8px;background:#2b2f38;font-size:11px}
.score{font-weight:700;color:#f0c24b}
.ttl{font-size:13px;font-weight:600;color:#e6e6e6;max-width:46%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dim{color:#9aa0a6;font-size:11px}
.open{margin-left:auto;color:#7cc4ff;font-size:11px;text-decoration:none}
.imgs{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.imgs img{width:100%;height:auto;display:block;border-radius:8px;background:#000;cursor:zoom-in}
.foot{display:flex;align-items:center;gap:14px;margin-top:9px;flex-wrap:wrap;font-size:11px;color:#c9ccd1}
.pf i{font-style:normal;color:#8b919a;margin-right:8px}
.btns{margin-left:auto;display:flex;gap:8px}
.btns button{border:0;border-radius:8px;padding:7px 16px;font-size:12px;cursor:pointer;font-weight:600}
.keep{background:#1f3a2b;color:#4ade80;border:1px solid #22c55e55}
.drop{background:#3a1f24;color:#f87171;border:1px solid #ef444455}
.keep.on{background:#22c55e;color:#04140a}.drop.on{background:#ef4444;color:#1b0507}
.bar{position:fixed;left:0;right:0;bottom:0;background:#101319ee;border-top:1px solid #24272e;padding:10px 20px;display:flex;align-items:center;gap:14px;font-size:12px}
.bar .stat{color:#c9ccd1}.bar .stat b{color:#fff}
.bar .btn{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:8px 16px;font-size:12px;font-weight:600;cursor:pointer}
.bar .ghost{background:#24272e;color:#c9ccd1;border:0;border-radius:8px;padding:8px 12px;cursor:pointer}
.bar .ml{margin-left:auto;display:flex;gap:8px}
#lb{position:fixed;inset:0;background:#000e;display:none;z-index:99;overflow:auto;text-align:center}
#lb img{display:block;margin:0 auto;max-width:none;cursor:zoom-out}
#lb .tip{position:fixed;top:12px;left:50%;transform:translateX(-50%);color:#ccc;font-size:12px;background:#000a;padding:6px 12px;border-radius:8px}
</style></head><body>
"""

nA = sum(1 for r in top if r['tier'] == 'A')
npos = sum(1 for r in top if r['l2_score'] > 0)
HEAD += f"""<h1>抖音直播間 · L2 標註（保留／剔除）</h1>
<div class="sub">100 間（① A 級 {nA}　② 有訊號 {npos - nA}　③ 0 分補位 {100 - npos}）｜每間 3 幀<b>全圖、原始尺寸 720×1280</b>，點圖可全螢幕放大。<br>
L2：每部位 3 幀中位（≥0.95 飽和記 0），≥2/3 幀達 TH 0.30 才算持續；A＝最高中位≥0.40 且≥2 幀；B＝雙部位中位≥0.25 且各≥2 幀。<br>
<b>標註存 localStorage，標完按右下「匯出 JSON」。</b>快捷鍵：1＝保留、2＝剔除。</div>
"""

BODY = '<div class="list">'
cut_a = nA
for r in top:
    if r['rank'] == 1:
        BODY += f'<div class="sec">① A 級 · 已達 L2 門檻（{nA} 間）</div>'
    if r['rank'] == cut_a + 1:
        BODY += f'<div class="sec">② 有訊號待複核（{npos - cut_a} 間）</div>'
    if r['rank'] == npos + 1:
        BODY += f'<div class="sec">③ 補位 · 0 分（{100 - npos} 間）</div>'
    BODY += card(r)
BODY += '</div>'

JS = r"""
<script>
const DATA = __DATA__;
const KEY = 'l2_label_v1';
let S = JSON.parse(localStorage.getItem(KEY) || '{}');
const cards = [...document.querySelectorAll('.card')];
function paint(){
  let k=0,d=0;
  cards.forEach(c=>{
    const st=S[c.dataset.rid];
    c.classList.toggle('keep', st==='keep');
    c.classList.toggle('drop', st==='drop');
    c.querySelector('.keep').classList.toggle('on', st==='keep');
    c.querySelector('.drop').classList.toggle('on', st==='drop');
    if(st==='keep')k++; if(st==='drop')d++;
  });
  document.getElementById('k').textContent=k;
  document.getElementById('d').textContent=d;
  document.getElementById('u').textContent=cards.length-k-d;
  if(document.getElementById('hide').checked){
    cards.forEach(c=>c.style.display = S[c.dataset.rid] ? 'none' : '');
  } else cards.forEach(c=>c.style.display='');
}
function mark(btn, st){
  const rid=btn.closest('.card').dataset.rid;
  if(S[rid]===st) delete S[rid]; else S[rid]=st;
  localStorage.setItem(KEY, JSON.stringify(S));
  paint();
}
function zoom(el){
  const lb=document.getElementById('lb');
  lb.querySelector('img').src=el.src;
  lb.style.display='block';
}
function closeLb(){ document.getElementById('lb').style.display='none'; }
function stamp(){ const t=new Date(); const p=n=>String(n).padStart(2,'0');
  return t.getFullYear()+p(t.getMonth()+1)+p(t.getDate())+'_'+p(t.getHours())+p(t.getMinutes()); }
function exportJSON(){
  const items = DATA.map(d=>({...d, decision: S[d.web_rid] || null, labeled: !!S[d.web_rid]}));
  const out = {created_at:new Date().toISOString(), round:'L2-1',
    source:'rooms_1000_v1 (web pool, 840 scored)',
    rule:{th:0.30, hi:0.40, mid:0.25, frames:3, parts:['shoulder','belly','leg']},
    counts:{keep:items.filter(i=>i.decision==='keep').length,
            drop:items.filter(i=>i.decision==='drop').length,
            unlabeled:items.filter(i=>!i.decision).length},
    items};
  const blob=new Blob([JSON.stringify(out,null,1)],{type:'application/json'});
  const a=document.createElement('a'); a.href=URL.createObjectURL(blob);
  a.download='l2_labels_'+stamp()+'.json'; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  return out;
}
function copyJSON(){ const o=exportJSON();
  navigator.clipboard.writeText(JSON.stringify(o,null,1)).then(()=>alert('已複製到剪貼簿')); }
function reset(){ if(confirm('清空所有標註？')){ S={}; localStorage.removeItem(KEY); paint(); } }
document.addEventListener('keydown',e=>{
  if(e.key==='Escape') closeLb();
  if(e.key==='1'||e.key==='2'){
    const vis=cards.filter(c=>c.style.display!=='none');
    const tgt=vis.find(c=>{const r=c.getBoundingClientRect(); return r.top>60 && r.top<innerHeight-120;})||vis[0];
    if(tgt) mark(tgt.querySelector(e.key==='1'?'.keep':'.drop'), e.key==='1'?'keep':'drop');
  }
});
document.getElementById('hide').addEventListener('change',paint);
paint();
</script>
"""

BAR = """<div id="lb" onclick="closeLb()"><div class="tip">點任意處或按 Esc 關閉</div><img></div>
<div class="bar">
  <span class="stat">保留 <b id="k">0</b>　剔除 <b id="d">0</b>　未標 <b id="u">100</b></span>
  <label class="stat"><input type="checkbox" id="hide"> 只顯示未標</label>
  <div class="ml">
    <button class="ghost" onclick="reset()">清空</button>
    <button class="ghost" onclick="copyJSON()">複製 JSON</button>
    <button class="btn" onclick="exportJSON()">匯出 JSON</button>
  </div>
</div>"""

out = os.path.join(BASE, 'run/l2_label_100_v2_fullsize.html')
with open(out, 'w', encoding='utf-8') as f:
    f.write(HEAD + BODY + BAR + JS.replace('__DATA__', DATA) + '</body></html>')
print('out', out, round(os.path.getsize(out) / 1048576, 1), 'MB')
