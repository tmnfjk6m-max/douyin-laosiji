#!/usr/bin/env python3
"""標註頁 v3（關鍵字批）：全尺寸 3 幀內嵌、保留/剔除、快捷鍵、localStorage、匯出 JSON。

用法：python3 pipeline/label_html_v3.py --streams run/kw_stream_v3.json --frames run/kw_frames3 --out run/l2_label_v3.html
"""
import argparse
import base64
import json
import os
import re

CSS = """
body{margin:0;background:#0f1115;color:#e8eaed;font:15px/1.6 -apple-system,"PingFang TC",sans-serif}
.bar{position:sticky;top:0;z-index:20;background:#151922;padding:10px 16px;display:flex;gap:14px;
 align-items:center;flex-wrap:wrap;border-bottom:1px solid #23262e}
.bar b{color:#f0c24b}.bar .sp{flex:1}
button{font-size:14px;padding:6px 12px;border-radius:8px;border:1px solid #32363f;background:#1d2230;
 color:#e8eaed;cursor:pointer}
button.on{background:#1f6f43;border-color:#2c9a5e}
.list{padding:16px;display:flex;flex-direction:column;gap:22px}
.card{background:#151922;border-radius:14px;overflow:hidden;border-left:5px solid #444}
.card.keep{border-left-color:#22c55e}.card.drop{border-left-color:#ef4444;opacity:.45}
.card.drop .imgs{filter:grayscale(.8)}
.hd{padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:13px}
.hd .ttl{font-weight:600;color:#fff;font-size:15px}.hd .dim{color:#8b93a1}
.imgs{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;background:#000}
.imgs img{width:100%;height:auto;display:block;cursor:zoom-in}
.btns{display:flex;gap:8px;padding:10px 14px}
.btns button{flex:1;padding:10px;font-size:15px}
.btns .keep.on{background:#166534}.btns .drop.on{background:#7f1d1d;border-color:#b91c1c}
.zoom{position:fixed;inset:0;background:#000e;display:none;align-items:center;justify-content:center;z-index:50}
.zoom img{max-width:98vw;max-height:98vh}
"""

JS = """
var KEY='l2_label_v3', st=JSON.parse(localStorage.getItem(KEY)||'{}');
function paint(c){var r=c.dataset.rid,v=st[r]||'';c.className='card'+(v?' '+v:'');
 c.querySelector('.keep').classList.toggle('on',v==='keep');c.querySelector('.drop').classList.toggle('on',v==='drop');}
function set(c,v){st[c.dataset.rid]=v;localStorage.setItem(KEY,JSON.stringify(st));paint(c);stat();}
function stat(){var k=0,d=0;for(var x in st){if(st[x]==='keep')k++;if(st[x]==='drop')d++;}
 document.getElementById('k').textContent='保留 '+k;document.getElementById('d').textContent='剔除 '+d;
 document.getElementById('n').textContent='已標 '+(k+d)+' / '+document.querySelectorAll('.card').length;}
function zoom(i){var z=document.getElementById('z');z.querySelector('img').src=i.src;z.style.display='flex';}
document.addEventListener('keydown',function(e){
 var cur=[...document.querySelectorAll('.card')].find(c=>{var r=c.getBoundingClientRect();return r.top<200&&r.bottom>200});
 if(!cur)return;
 if(e.key==='1'||e.key==='k'){set(cur,'keep');cur.scrollIntoView({block:'center'});}
 if(e.key==='2'||e.key==='x'){set(cur,'drop');cur.scrollIntoView({block:'center'});}
});
function onlyUnlabeled(){document.querySelectorAll('.card').forEach(c=>{c.style.display=st[c.dataset.rid]?'none':''});}
function showAll(){document.querySelectorAll('.card').forEach(c=>c.style.display='');}
function exportJSON(){
 var out={};document.querySelectorAll('.card').forEach(c=>{var r=c.dataset.rid;
  out[r]={label:st[r]||'',bucket:c.dataset.bucket,title:c.dataset.title};});
 var blob=new Blob([JSON.stringify({exported_at:new Date().toISOString(),items:out},null,1)],{type:'application/json'});
 var a=document.createElement('a');a.href=URL.createObjectURL(blob);
 a.download='l2_labels_v3_'+new Date().toISOString().slice(0,16).replace(/[-:T]/g,'')+'.json';a.click();
}
function clearAll(){if(confirm('清空本輪所有標註？')){st={};localStorage.setItem(KEY,'{}');
 document.querySelectorAll('.card').forEach(paint);stat();}}
"""


def build(streams, frames_dir, out, max_n=200):
    data = json.load(open(streams, encoding='utf-8'))
    cards = []
    used = 0
    for rid, r in data.items():
        d = os.path.join(frames_dir, rid)
        if not os.path.isdir(d):
            continue
        imgs = sorted([f for f in os.listdir(d) if f.endswith('.jpg')])[:3]
        if len(imgs) < 2:
            continue
        used += 1
        src = ''.join('<img src="data:image/jpeg;base64,%s">' % base64.b64encode(
            open(os.path.join(d, f), 'rb').read()).decode() for f in imgs)
        title = (r.get('title') or '（無標題）').replace('<', '').replace('"', '＂')
        nick = (r.get('nickname') or '—').replace('<', '')
        cards.append(
            '<div class="card" data-rid="%s" data-bucket="%s" data-title="%s">'
            '<div class="hd"><span class="ttl">%s</span>'
            '<span class="dim">@%s · %s · %s</span>'
            '<a style="color:#4ea1ff" href="https://live.douyin.com/%s" target="_blank">開直播間</a></div>'
            '<div class="imgs">%s</div>'
            '<div class="btns"><button class="keep" onclick="set(this.closest(\'.card\'),\'keep\')">✓ 保留 (1)</button>'
            '<button class="drop" onclick="set(this.closest(\'.card\'),\'drop\')">✕ 剔除 (2)</button></div></div>'
            % (rid, r.get('bucket', ''), title, title, nick, rid, r.get('bucket', ''), rid, src))
        if used >= max_n:
            break

    html = ('<!doctype html><meta charset="utf-8"><title>L2 標註 v3（關鍵字批）</title><style>' + CSS + '</style>'
            '<div class="bar"><b id="k">保留 0</b><b id="d">剔除 0</b><span id="n">已標 0</span>'
            '<span class="sp"></span>'
            '<button onclick="onlyUnlabeled()">只看未標</button>'
            '<button onclick="showAll()">全部</button>'
            '<button onclick="exportJSON()">匯出 JSON</button>'
            '<button onclick="clearAll()">清空</button>'
            '<span class="dim">快捷鍵 1=保留 2=剔除</span></div>'
            '<div class="list">' + ''.join(cards) + '</div>'
            '<div class="zoom" id="z" onclick="this.style.display=\'none\'"><img></div>'
            '<script>' + JS + 'document.querySelectorAll(".card").forEach(paint);stat();</script>')
    open(out, 'w', encoding='utf-8').write(html)
    print('OUT', out, 'cards', used, 'mb', round(len(html) / 1e6, 1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', required=True)
    ap.add_argument('--frames', default='run/kw_frames3')
    ap.add_argument('--out', required=True)
    ap.add_argument('--max', type=int, default=200)
    a = ap.parse_args()
    build(a.streams, a.frames, a.out, a.max)
