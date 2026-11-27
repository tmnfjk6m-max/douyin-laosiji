#!/usr/bin/env python3
"""按關鍵字採集抖音直播房間（搜尋頁 type=live），輸出 web_rid 清單。

用法：python3 collect_kw_v1.py --kw 舞蹈 [--max 110] [--rounds 26]
輸出：run/kw/<kw>.json（list of web_rid）
"""
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.abspath(os.path.join(HERE, '..', 'run', 'kw'))

TPL = """
const kw = decodeURIComponent('{KW}');
const p = await openTab('https://www.douyin.com/search/' + encodeURIComponent(kw) + '?type=live');
await sleep(6000);
const seen = new Set();
for (let i = 0; i < {ROUNDS}; i++) {{
  const ids = await p.evaluate(() => Array.from(document.querySelectorAll('a')).map(a => a.href)
    .map(h => (h.match(/live\\.douyin\\.com\\/(\\d{{6,}})/) || [])[1]).filter(Boolean));
  ids.forEach(id => seen.add(id));
  if (seen.size >= {MAX}) break;
  await p.mouse.wheel(0, 1400).catch(() => {{}});
  await sleep(1600);
}}
console.log('ROOMLIST:' + JSON.stringify(Array.from(seen)));
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kw', required=True)
    ap.add_argument('--max', type=int, default=110)
    ap.add_argument('--rounds', type=int, default=26)
    a = ap.parse_args()
    os.makedirs(RUN, exist_ok=True)
    js_path = os.path.join(RUN, '_kw.js')
    with open(js_path, 'w', encoding='utf-8') as f:
        f.write(TPL.format(KW=a.kw, MAX=a.max, ROUNDS=a.rounds))
    p = subprocess.run(['aside', 'repl', '--file', js_path], capture_output=True, text=True, timeout=150)
    m = re.search(r'ROOMLIST:(\[[^\]]*\])', p.stdout)
    if not m:
        print('FAIL', (p.stdout or '')[-200:], (p.stderr or '')[-200:])
        sys.exit(1)
    ids = json.loads(m.group(1))
    out = os.path.join(RUN, f'{a.kw}.json')
    json.dump(ids, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{a.kw}: {len(ids)} rooms -> {out}')


if __name__ == '__main__':
    main()
