#!/usr/bin/env python3
"""產生人工審核清單 review_vN.html：縮圖 + 三段數據 + 好／不好標記 + 匯出 JSON。

用法：python pipeline/build_review_v1.py [--out review_v2.html]
"""
import argparse, base64, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))

TPL = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>抖音老司机 · 審核清單 __VER__</title>
<style>
:root{--bg:#12100e;--card:#1d1a17;--line:#332c26;--txt:#efe7dd;--dim:#a2948a;--amber:#e8a33d;--ok:#5fd08a;--bad:#e0625d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.5 -apple-system,"PingFang TC","Heiti TC",sans-serif}
header{position:sticky;top:0;background:rgba(18,16,14,.95);border-bottom:1px solid var(--line);padding:12px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap;z-index:5}
h1{font-size:17px;margin:0;letter-spacing:.03em}
.stat{color:var(--dim);font-size:13px}.stat b{color:var(--txt)}
button{background:#2a241e;color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:7px 12px;font-size:13px;cursor:pointer}
button:hover{border-color:var(--amber)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.card.good{border-color:var(--ok)}.card.bad{border-color:var(--bad)}.card.skip{opacity:.45}
.thumb{width:100%;aspect-ratio:9/16;object-fit:cover;background:#000;display:block}
.body{padding:10px 12px;display:flex;flex-direction:column;gap:6px}
.name{font-weight:600;font-size:14px}.title{color:var(--dim);font-size:12px;height:2.6em;overflow:hidden}
.row{font-size:12px;color:var(--dim);display:flex;gap:8px;flex-wrap:wrap}
.val{color:var(--amber);font-variant-numeric:tabular-nums}
.acts{display:flex;gap:6px;padding:0 12px 12px}
.acts button{flex:1}
.b-not.on{border-color:var(--bad);color:var(--bad)}
.g-but.on{border-color:var(--ok);color:var(--ok)}
select,input.note{width:100%;background:#231f1b;color:var(--txt);border:1px solid var(--line);border-radius:6px;padding:5px 7px;font-size:12px}
.hide{display:none}
a{color:var(--amber)}
footer{padding:20px;color:var(--dim);font-size:12px}
</style></head><body>
<header>
  <h1>審核清單 __VER__</h1>
  <div class="stat">總 <b id="n-all">0</b> · 好 <b id="n-good" style="color:var(--ok)">0</b> · 不好 <b id="n-bad" style="color:var(--bad)">0</b> · 未標 <b id="n-none">0</b></div>
  <button onclick="exportJson()">匯出標記 JSON</button>
  <button onclick="copyJson()">複製 JSON</button>
  <button onclick="clearAll()">清空標記</button>
  <span class="stat">標記自動存本機瀏覽器（localStorage）</span>
</header>
<div class="grid" id="grid"></div>
<footer>分數說明：肩／腹／腿＝該部位膚色占人體像素比（取三幀最大值）；MX＝三段最大；T1＝構圖度（景別完整度 0.4＋正面朝向 0.35＋光線 0.25）。分數只做排序，不是事實判定，請以截圖為準。</footer>
<script>
const ROOMS = __ROOMS__;
const THUMBS = __THUMBS__;
const KEY = 'laosiji_review_marks';
let marks = JSON.parse(localStorage.getItem(KEY) || '{}');
const REASONS = ['（未填原因）','泳裝／比基尼','淺色牆面或床','手部／桌面入框','動畫或遊戲畫面','多人畫面誤抓','其他'];
function f(x){return (x==null)?'—':(x*100).toFixed(0)+'%'}
function render(){
  const g = document.getElementById('grid'); g.innerHTML='';
  ROOMS.forEach(r=>{
    const m = marks[r.id]||{};
    const el = document.createElement('div');
    el.className='card'+(m.v==='good'?' good':m.v==='bad'?' bad':m.v==='skip'?' skip':'');
    el.innerHTML = `
      <img class="thumb" loading="lazy" src="${THUMBS[r.id]||''}" alt="${r.name||''}">
      <div class="body">
        <div class="name">${r.name||'主播'}</div>
        <div class="title">${(r.title||'').slice(0,40)}</div>
        <div class="row"><span>肩 <b class="val">${f(r.sh)}</b></span><span>腹 <b class="val">${f(r.be)}</b></span><span>腿 <b class="val">${f(r.le)}</b></span><span>MX <b class="val">${f(r.mx)}</b></span><span>T1 <b class="val">${f(r.t1)}</b></span></div>
        <div class="row"><a href="https://live.douyin.com/${r.rid}" target="_blank" rel="noopener">直播入口</a><span>id ${r.id}</span></div>
        <select class="reason ${m.v==='bad'?'':'hide'}" data-id="${r.id}">${REASONS.map(x=>`<option${m.reason===x?' selected':''}>${x}</option>`).join('')}</select>
        <input class="note" placeholder="備註（可留空）" value="${(m.note||'').replace(/"/g,'&quot;')}" data-id="${r.id}">
      </div>
      <div class="acts">
        <button class="g-but ${m.v==='good'?'on':''}" onclick="setV('${r.id}','good')">好</button>
        <button class="b-not ${m.v==='bad'?'on':''}" onclick="setV('${r.id}','bad')">不好</button>
        <button onclick="setV('${r.id}','skip')">跳過</button>
      </div>`;
    g.appendChild(el);
  });
  g.querySelectorAll('select.reason').forEach(s=>s.onchange=()=>{const id=s.dataset.id;marks[id]=marks[id]||{};marks[id].reason=s.value; save();});
  g.querySelectorAll('input.note').forEach(i=>i.oninput=()=>{const id=i.dataset.id;marks[id]=marks[id]||{};marks[id].note=i.value; save();});
  stats();
}
function setV(id,v){marks[id]=marks[id]||{};marks[id].v=v; if(v!=='bad'){delete marks[id].reason;} save(); render();}
function save(){localStorage.setItem(KEY, JSON.stringify(marks));}
function stats(){
  let g=0,b=0;
  ROOMS.forEach(r=>{const m=marks[r.id]||{}; if(m.v==='good')g++; else if(m.v==='bad')b++;});
  document.getElementById('n-all').textContent=ROOMS.length;
  document.getElementById('n-good').textContent=g;
  document.getElementById('n-bad').textContent=b;
  document.getElementById('n-none').textContent=ROOMS.length-g-b;
}
function payload(){
  const items = ROOMS.map(r=>{const m=marks[r.id]||{};return {owner_id:r.id,name:r.name,verdict:m.v||null,reason:m.reason||null,note:m.note||''};}).filter(x=>x.verdict);
  return {exported_at:new Date().toISOString(), source:'review ___VER___', total:ROOMS.length, marked:items.length, items};
}
function exportJson(){
  const s = JSON.stringify(payload(), null, 2);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([s],{type:'application/json'}));
  a.download = 'review_marks___STAMP__.json'; a.click(); URL.revokeObjectURL(a.href);
}
function copyJson(){navigator.clipboard.writeText(JSON.stringify(payload())).then(()=>alert('已複製，可貼到對話裡'));}
function clearAll(){if(confirm('清空所有標記？')){marks={};save();render();}}
render();
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ver', default='v1')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    rooms = json.loads(open(os.path.join(SITE, 'data', 'rooms.js'), encoding='utf-8')
                       .read().split('=', 1)[1].strip().rstrip(';'))
    rooms.sort(key=lambda r: (-(r.get('mx') or 0), -(r.get('t1') or 0)))
    thumbs = {}
    for r in rooms:
        p = os.path.join(SITE, r.get('thumb') or '')
        if r.get('thumb') and os.path.exists(p):
            thumbs[r['id']] = 'data:image/jpeg;base64,' + base64.b64encode(open(p, 'rb').read()).decode()
    html = (TPL.replace('__ROOMS__', json.dumps(rooms, ensure_ascii=False, separators=(',', ':')))
               .replace('__THUMBS__', json.dumps(thumbs, ensure_ascii=False, separators=(',', ':')))
               .replace('__VER__', a.ver)
               .replace('___VER___', a.ver)
               .replace('__STAMP__', a.ver))
    out = os.path.join(SITE, a.out or f'review_{a.ver}.html')
    open(out, 'w', encoding='utf-8').write(html)
    print(f'{out} {os.path.getsize(out)/1e6:.1f}MB · rooms={len(rooms)} thumbs={len(thumbs)}')


if __name__ == '__main__':
    main()
