#!/usr/bin/env python3
"""產出「好不好跳過」審核頁（自包含 HTML，縮圖內嵌 base64）。

輸入：
  data/side_unreviewed_v1.json（9 間未審核）
  data/rooms.js（17 間已上首頁）
  可選 --v15 run/rescore_v1.json，若有同 rid 的分數就一併顯示
輸出：
  review_audit_v1.html
"""
import argparse, base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
os.chdir(SITE)
sys.path.insert(0, HERE)
import cv2  # noqa: E402


def thumb_b64(rel):
    p = os.path.join(SITE, rel) if rel else None
    if not p or not os.path.exists(p):
        return ''
    img = cv2.imread(p)
    if img is None:
        return ''
    h, w = img.shape[:2]
    nw = 300
    img = cv2.resize(img, (nw, int(h * nw / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 72])
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode() if ok else ''


def bar(v):
    v = max(0.0, min(1.0, float(v or 0)))
    return f'<div class="bar"><span style="width:{v*100:.0f}%"></span></div>'


def card(r, group, v15=None):
    rid = str(r.get('rid'))
    img = thumb_b64(r.get('thumb'))
    sh, be, le = r.get('sh', 0), r.get('be', 0), r.get('le', 0)
    v15s = ''
    if v15:
        v15s = (f'<div class="v15">v15：mx {v15.get("mx",0):.2f} · '
                f'{v15.get("shoulder",0):.2f}/{v15.get("belly",0):.2f}/{v15.get("leg",0):.2f}</div>')
    return f'''<div class="card" data-rid="{rid}" data-group="{group}" data-name="{r.get('name','')}">
  <div class="pic">{'<img src="' + img + '" loading="lazy">' if img else '<div class="noimg">無圖</div>'}</div>
  <div class="meta">
    <div class="name">{r.get('name','')}</div>
    <div class="title">{r.get('title','') or ''}</div>
    <div class="scores">
      <label>肩 {sh:.2f}{bar(sh)}</label>
      <label>腹 {be:.2f}{bar(be)}</label>
      <label>腿 {le:.2f}{bar(le)}</label>
    </div>
    <div class="old">v2：mx {r.get('mx',0):.2f} · T1 {r.get('t1',0):.2f}</div>
    {v15s}
    <div class="acts">
      <button class="keep">保留</button>
      <button class="skip">跳過</button>
      <a class="live" href="{r.get('url','')}" target="_blank">開直播頁</a>
    </div>
  </div>
</div>'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='review_audit_v1.html')
    ap.add_argument('--v15', default='run/rescore_v1.json')
    a = ap.parse_args()

    side = json.load(open('data/side_unreviewed_v1.json', encoding='utf-8'))
    rooms = json.loads(open('data/rooms.js', encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
    v15map = {}
    if os.path.exists(a.v15):
        for r in json.load(open(a.v15, encoding='utf-8')):
            v15map[str(r['rid'])] = r['v15']

    cards_c = '\n'.join([card(r, 'unreviewed', v15map.get(str(r.get('rid')))) for r in side])
    cards_b = '\n'.join([card(r, 'onsite', v15map.get(str(r.get('rid')))) for r in rooms])

    html = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>抖音老司機 · 去留審核 v1</title>
<style>
:root{{--bg:#0f1115;--fg:#e8eaf0;--mut:#8b93a7;--ok:#22c55e;--no:#ef4444;--card:#181b22;--line:#262b36}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,"PingFang TC",sans-serif}}
header{{position:sticky;top:0;z-index:9;background:#0f1115ee;backdrop-filter:blur(8px);padding:14px 20px;border-bottom:1px solid var(--line)}}
h1{{font-size:17px;margin:0 0 8px}}
.stat{{color:var(--mut);font-size:13px}}
.stat b{{color:var(--fg)}}
.actions{{margin-top:10px;display:flex;gap:10px;flex-wrap:wrap}}
button{{cursor:pointer;border:1px solid var(--line);background:#222836;color:var(--fg);padding:7px 14px;border-radius:8px;font-size:13px}}
button.keep.on{{background:var(--ok);border-color:var(--ok);color:#04140a}}
button.skip.on{{background:var(--no);border-color:var(--no);color:#1a0303}}
#export{{background:#2563eb;border-color:#2563eb;color:#fff}}
h2{{font-size:15px;margin:26px 20px 10px;color:#c7cddb}}
.wrap{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;padding:0 20px 40px}}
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
.live{{margin-left:auto;font-size:12px;color:#60a5fa;text-decoration:none}}
</style></head><body>
<header>
  <h1>抖音老司機 · 去留審核 v1</h1>
  <div class="stat">共 <b id="total">{len(side)+len(rooms)}</b> 間｜保留 <b id="cKeep">0</b>｜跳過 <b id="cSkip">0</b>｜未決 <b id="cPend">{len(side)+len(rooms)}</b></div>
  <div class="actions">
    <button id="export">匯出 JSON</button>
    <button id="clear">清除全部選擇</button>
  </div>
</header>
<h2>未審核 9 間（決定去留）</h2>
<div class="wrap">{cards_c}</div>
<h2>已上首頁 17 間（複核，標記跳過＝下架）</h2>
<div class="wrap">{cards_b}</div>
<script>
const chosen = {{}};
function refresh(){{
  let k=0,s=0;
  document.querySelectorAll('.card').forEach(c=>{{
    const v = chosen[c.dataset.rid];
    c.classList.toggle('keep', v==='keep');
    c.classList.toggle('skip', v==='skip');
    if(v==='keep')k++; if(v==='skip')s++;
  }});
  cKeep.textContent=k; cSkip.textContent=s;
  cPend.textContent=document.querySelectorAll('.card').length-k-s;
}}
document.querySelectorAll('.card').forEach(c=>{{
  const rid=c.dataset.rid;
  c.querySelector('.keep').onclick=()=>{{chosen[rid]='keep';refresh()}};
  c.querySelector('.skip').onclick=()=>{{chosen[rid]='skip';refresh()}};
}});
document.getElementById('clear').onclick=()=>{{for(const k in chosen)delete chosen[k];refresh()}};
document.getElementById('export').onclick=()=>{{
  const out={{exported_at:new Date().toISOString(),source:'review_audit_v1',
    decisions:[],undecided:[]}};
  document.querySelectorAll('.card').forEach(c=>{{
    const rid=c.dataset.rid,d=chosen[rid];
    const item={{rid,group:c.dataset.group,name:c.dataset.name,decision:d||'undecided'}};
    if(d)out.decisions.push(item); else out.undecided.push(item);
  }});
  const blob=new Blob([JSON.stringify(out,null,1)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download='audit_choice_v1.json';a.click();
}};
refresh();
</script></body></html>'''
    open(a.out, 'w', encoding='utf-8').write(html)
    print(f'WROTE {a.out} {len(html)/1024:.0f}KB cards={len(side)+len(rooms)}')


if __name__ == '__main__':
    main()
