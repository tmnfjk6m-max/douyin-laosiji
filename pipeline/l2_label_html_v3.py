#!/usr/bin/env python3
"""關鍵字池 L2 標註頁 v3：前 100 間，每間 3 幀全尺寸內嵌，保留/剔除 + 匯出 JSON。

用法：python3 pipeline/l2_label_html_v3.py --all run/kw_strict_v18_all.json \
        --rooms run/kw_rooms_v1.json --out run/kw_label_100_v1.html --n 100
"""
import argparse
import base64
import json
import os

FRAMES = '/tmp/scan'


def data_uri(rid, i):
    p = os.path.join(FRAMES, str(rid), '%02d.jpg' % i)
    if not os.path.exists(p):
        return ''
    return 'data:image/jpeg;base64,' + base64.b64encode(open(p, 'rb').read()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', required=True)
    ap.add_argument('--rooms', default='')
    ap.add_argument('--out', required=True)
    ap.add_argument('--n', type=int, default=100)
    a = ap.parse_args()

    rows = json.load(open(a.all))
    meta = {}
    if a.rooms and os.path.exists(a.rooms):
        for r in json.load(open(a.rooms)):
            meta[str(r['web_rid'])] = r
    rows.sort(key=lambda r: -float(r.get('p19') if r.get('p19') is not None else (r.get('mx_frame') or 0)))
    rows = rows[:a.n]

    cards = []
    for k, r in enumerate(rows, 1):
        rid = str(r['web_rid'])
        m = meta.get(rid, {})
        pf = r.get('per_frame') or []
        if isinstance(pf, str):
            pf = [{'sh': 0, 'be': 0, 'le': 0}]
        badge = r.get('tier') or 'C'
        lines = ' · '.join('%d. 肩%.2f 腹%.2f 腿%.2f' % (i + 1, f.get('sh', 0), f.get('be', 0), f.get('le', 0))
                           for i, f in enumerate(pf))
        titles = (r.get('title') or '').replace('<', '(')
        bks = ','.join(m.get('buckets') or [])
        imgs = ''.join(
            '<div class=f><img src="' + (data_uri(rid, i) or '') + '" data-rid="' + rid + '" data-n="' + str(i) + '" '
            'onclick="zoom(this)" ' + ('' if data_uri(rid, i) else 'style="display:none"') + '></div>'
            for i in (1, 2, 3))
        cards.append(
            '<section class=card data-rid="' + rid + '"><header>'
            '<span class="idx">#' + str(k) + '</span><span class="tier t' + badge + '">' + badge + '</span>'
            '<span class=rid><a href="https://live.douyin.com/' + rid + '" target=_blank>' + rid + '</a></span>'
            '<span class=bk>' + bks + '</span><b class=score>mx ' + ('%.3f' % (r.get('mx_frame') or 0)) + '</b>'
            '</header><div class=ttl>' + titles + '</div><div class=pf>' + lines + '</div>'
            '<div class=imgs>' + imgs + '</div>'
            '<div class=btns><button class=keep onclick="mark(\'' + rid + '\',\'keep\',this)">保留 (1)</button>'
            '<button class=drop onclick="mark(\'' + rid + '\',\'drop\',this)">剔除 (2)</button></div>'
            '</section>')

    html = '''<!doctype html><html><head><meta charset=utf-8><title>關鍵字池 L2 標註 100</title><style>
body{font:13px/1.55 -apple-system,Helvetica;background:#0f1114;color:#e6e6e6;margin:0;padding:0 16px 60px}
.bar{position:sticky;top:0;z-index:9;background:#0f1114e6;backdrop-filter:blur(6px);padding:10px 0;border-bottom:1px solid #23262b;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.bar b{font-size:14px}.bar span.stat{color:#9aa4b2}.bar button{background:#1c2026;color:#e6e6e6;border:1px solid #31363d;border-radius:6px;padding:6px 10px;cursor:pointer}
.bar button.on{background:#2a6df4;border-color:#2a6df4}
.card{border:1px solid #23262b;border-radius:10px;margin:14px 0;padding:10px 12px;background:#14171b}
.card.k_keep{border-color:#2f9e44;box-shadow:0 0 0 1px #2f9e44 inset}
.card.k_drop{border-color:#e03131;box-shadow:0 0 0 1px #e03131 inset}
header{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.idx{font-weight:700;font-size:15px}.tier{font-size:11px;padding:1px 6px;border-radius:4px;background:#333}
.tA{background:#2a6df4}.tB{background:#b07d00;color:#111}.score{color:#9aa4b2;font-weight:500}
.ttl{margin:6px 0;color:#cfd6e0}.pf{color:#7f8a99;font-size:11.5px}
.rid a{color:#6ea8ff;text-decoration:none;font-size:12px}.bk{font-size:11px;color:#8bd18b}
.imgs{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0}
.imgs img{width:100%;height:auto;border-radius:6px;cursor:zoom-in;background:#000}
.btns{display:flex;gap:10px}.btns button{flex:1;padding:8px;border-radius:8px;border:1px solid #31363d;background:#1c2026;color:#e6e6e6;cursor:pointer;font-size:13px}
.btns .keep:hover{background:#2f9e44;border-color:#2f9e44}.btns .drop:hover{background:#e03131;border-color:#e03131}
.btns .keep.sel{background:#2f9e44;border-color:#2f9e44}.btns .drop.sel{background:#e03131;border-color:#e03131}
#zoom{position:fixed;inset:0;background:#000e;display:none;z-index:99;align-items:center;justify-content:center}
#zoom img{max-width:98vw;max-height:98vh}
@media(max-width:820px){.imgs{grid-template-columns:1fr}}
</style></head><body>
<div class=bar><b>關鍵字池 L2 標註</b><span class=stat id=nstat></span>
<button onclick="setFilter('all',this)" class="on">全部</button>
<button onclick="setFilter('unmarked',this)">只看未標</button>
<button onclick="exportJSON()">匯出 JSON</button>
<span class=stat>快捷：滑到卡片按 1=保留 / 2=剔除</span></div>
''' + '\n'.join(cards) + '''
<div id=zoom onclick="this.style.display='none'"><img id=zimg></div>
<script>
var KEY='kw_l2_labels_v3';var labels=JSON.parse(localStorage.getItem(KEY)||'{}');var filter='all';
function save(){localStorage.setItem(KEY,JSON.stringify(labels));stat()}
function paint(){document.querySelectorAll('.card').forEach(function(c){var k=labels[c.dataset.rid];c.classList.toggle('k_keep',k==='keep');c.classList.toggle('k_drop',k==='drop');c.querySelector('.keep').classList.toggle('sel',k==='keep');c.querySelector('.drop').classList.toggle('sel',k==='drop');
if(filter==='unmarked'){c.style.display=k?'none':''}else{c.style.display=''}});stat()}
function mark(rid,v,btn){labels[rid]=v;save();paint()}
function stat(){var n=Object.keys(labels).length;var k=Object.values(labels).filter(function(v){return v==='keep'}).length;document.getElementById('nstat').textContent='已標 '+n+' / 保留 '+k+' / 剔除 '+(n-k)}
function setFilter(f,btn){filter=f;document.querySelectorAll('.bar button').forEach(function(b){b.classList.remove('on')});btn.classList.add('on');paint()}
function zoom(img){if(!img.src||img.src.slice(0,5)!=='data:')return;document.getElementById('zimg').src=img.src;document.getElementById('zoom').style.display='flex'}
function exportJSON(){var rows=[];document.querySelectorAll('.card').forEach(function(c){var rid=c.dataset.rid;rows.push({web_rid:rid,label:labels[rid]||'',title:c.querySelector('.ttl').textContent})});
var out={exported_at:new Date().toISOString(),key:KEY,keep:Object.values(labels).filter(function(v){return v==='keep'}).length,drop:Object.values(labels).filter(function(v){return v==='drop'}).length,rooms:rows};
var b=new Blob([JSON.stringify(out,null,1)],{type:'application/json'});var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='kw_l2_labels_'+Date.now()+'.json';a.click()}
document.addEventListener('keydown',function(e){var c=document.elementFromPoint(innerWidth/2,innerHeight/2);var card=c&&c.closest?c.closest('.card'):null;if(!card)return;if(e.key==='1'){labels[card.dataset.rid]='keep';save();paint()}if(e.key==='2'){labels[card.dataset.rid]='drop';save();paint()}});
paint();
</script></body></html>'''
    open(a.out, 'w').write(html)
    print('OUT', a.out, os.path.getsize(a.out) // 1024, 'KB', 'rooms', len(rows))


if __name__ == '__main__':
    main()
