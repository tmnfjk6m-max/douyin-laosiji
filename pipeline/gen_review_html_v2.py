#!/usr/bin/env python3
"""第二版審核頁：只審 rooms.js 裡 audit == 'pending' 的房間（本輪 8 間）。

複用 v1 的縮圖與分數條，頁面精簡。輸出 review_audit_v2.html。
用法：python3 gen_review_html_v2.py [--out review_audit_v2.html]
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
import gen_review_html_v1 as G  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='review_audit_v2.html')
    ap.add_argument('--v15', default='run/rescore_v1.json')
    a = ap.parse_args()

    rooms = json.loads(open('data/rooms.js', encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
    pend = [r for r in rooms if r.get('audit') == 'pending']
    v15map = {}
    if os.path.exists(a.v15):
        for r in json.load(open(a.v15, encoding='utf-8')):
            v15map[str(r['rid'])] = r['v15']

    cards = '\n'.join([G.card(r, 'pending', v15map.get(str(r.get('rid')))) for r in pend])

    html = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>抖音老司機 · 待定 8 間審核 v2</title>
<style>
:root{{--bg:#0f1115;--fg:#e8eaf0;--mut:#8b93a7;--ok:#22c55e;--no:#ef4444;--card:#181b22;--line:#262b36}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,"PingFang TC",sans-serif}}
header{{position:sticky;top:0;z-index:9;background:#0f1115ee;backdrop-filter:blur(8px);padding:14px 20px;border-bottom:1px solid var(--line)}}
h1{{font-size:17px;margin:0 0 8px}}
.sub{{color:var(--mut);font-size:12px;margin-bottom:8px}}
.stat{{color:var(--mut);font-size:13px}}
.stat b{{color:var(--fg)}}
button{{cursor:pointer;border:1px solid var(--line);background:#222836;color:var(--fg);padding:7px 14px;border-radius:8px;font-size:13px;margin-top:10px}}
#export{{background:#2563eb;border-color:#2563eb;color:#fff}}
.wrap{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;padding:16px 20px 40px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}}
.card.keep{{border-color:var(--ok);box-shadow:0 0 0 1px var(--ok) inset}}
.card.skip{{border-color:var(--no);opacity:.65}}
.pic{{background:#0b0d11;aspect-ratio:16/10;display:flex;align-items:center;justify-content:center}}
.pic img{{width:100%;height:100%;object-fit:cover}}
.noimg{{color:var(--mut);font-size:12px}}
.meta{{padding:10px 12px 12px;display:flex;flex-direction:column;gap:6px}}
.name{{font-weight:600;font-size:15px}}
.title{{color:var(--mut);font-size:12px;min-height:16px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.scores label{{display:block;font-size:12px;color:var(--mut);margin-top:4px}}
.bar{{height:5px;background:#2a3040;border-radius:3px;margin-top:3px;overflow:hidden}}
.bar span{{display:block;height:100%;background:linear-gradient(90deg,#3b82f6,#8b5cf6)}}
.old,.v15{{font-size:12px;color:var(--mut)}}
.acts{{display:flex;gap:8px;margin-top:8px;align-items:center}}
.acts button{{margin-top:0}}
.live{{margin-left:auto;font-size:12px;color:#60a5fa;text-decoration:none}}
</style></head><body>
<header>
  <h1>抖音老司機 · 待定 8 間審核 v2</h1>
  <div class="sub">上一版已落地：保留 1、跳過 17，首頁現為 9 間。這 8 間是上一輪未表態的。</div>
  <div class="stat">共 <b>{len(pend)}</b> 間｜保留 <b id="cKeep">0</b>｜跳過 <b id="cSkip">0</b>｜未決 <b id="cPend">{len(pend)}</b></div>
  <button id="export">匯出 JSON</button>
  <button id="clear">清除</button>
</header>
<div class="wrap">{cards}</div>
<script>
const chosen = {{}};
function refresh(){{let k=0,s=0,t=0;
  document.querySelectorAll('.card').forEach(c=>{{const v=chosen[c.dataset.rid];
    c.classList.toggle('keep',v==='keep');c.classList.toggle('skip',v==='skip');
    t++; if(v==='keep')k++; if(v==='skip')s++;}});
  cKeep.textContent=k;cSkip.textContent=s;cPend.textContent=t-k-s;}}
document.querySelectorAll('.card').forEach(c=>{{
  c.querySelector('.keep').onclick=()=>{{chosen[c.dataset.rid]='keep';refresh()}};
  c.querySelector('.skip').onclick=()=>{{chosen[c.dataset.rid]='skip';refresh()}};}});
document.getElementById('clear').onclick=()=>{{for(const k in chosen)delete chosen[k];refresh()}};
document.getElementById('export').onclick=()=>{{
  const out={{exported_at:new Date().toISOString(),source:'review_audit_v2',decisions:[],undecided:[]}};
  document.querySelectorAll('.card').forEach(c=>{{
    const d=chosen[c.dataset.rid];
    const it={{rid:c.dataset.rid,group:'pending',name:c.dataset.name,decision:d||'undecided'}};
    (d?out.decisions:out.undecided).push(it);}});
  const blob=new Blob([JSON.stringify(out,null,1)],{{type:'application/json'}});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  a.download='audit_choice_v2.json';a.click();}};
refresh();
</script></body></html>'''
    open(a.out, 'w', encoding='utf-8').write(html)
    print(f'WROTE {a.out} {len(html)/1024:.0f}KB cards={len(pend)}')


if __name__ == '__main__':
    main()
