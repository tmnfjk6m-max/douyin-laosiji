#!/usr/bin/env python3
"""交叉比對：X（980 間在播池 v2/v15）× Y（17 間 goodset 復播紀錄）× rooms.js 舊分數。

用法：python3 cross_compare_v1.py [--x run/rescore_v1.json] [--md docs/cross_compare_v1.md]
"""
import argparse, json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, '..'))
BASE = os.getcwd()


def pct(vals, q):
    if not vals:
        return 0
    s = sorted(vals)
    i = int(round((len(s) - 1) * q))
    return s[max(0, min(i, len(s) - 1))]


def spearman(xs, ys):
    n = len(xs)
    if n < 5:
        return None
    rx = {v: i for i, v in enumerate(sorted(range(n), key=lambda i: xs[i]))}
    ry = {v: i for i, v in enumerate(sorted(range(n), key=lambda i: ys[i]))}
    rk_x = [0] * n
    rk_y = [0] * n
    for i in range(n):
        rk_x[rx[i]] = i + 1
        rk_y[ry[i]] = i + 1
    mx, my = st.mean(rk_x), st.mean(rk_y)
    num = sum((a - mx) * (b - my) for a, b in zip(rk_x, rk_y))
    den = (sum((a - mx) ** 2 for a in rk_x) * sum((b - my) ** 2 for b in rk_y)) ** 0.5
    return num / den if den else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--x', default='run/rescore_v1.json')
    ap.add_argument('--md', default='docs/cross_compare_v1.md')
    a = ap.parse_args()

    def p2(p):
        return p if os.path.isabs(p) else os.path.join(BASE, p)

    x = json.load(open(p2(a.x), encoding='utf-8'))
    rooms = json.loads(open(os.path.join(SITE, 'data', 'rooms.js'), encoding='utf-8')
                       .read().split('=', 1)[1].strip().rstrip(';'))
    ylog = []
    lp = os.path.join(BASE, 'run', 'goodset_log_v1.jsonl')
    if os.path.exists(lp):
        for line in open(lp, encoding='utf-8'):
            line = line.strip()
            if line:
                ylog.append(json.loads(line))

    v2 = [r['v2']['mx'] for r in x]
    v15 = [r['v15']['mx'] for r in x]
    d = [b - c for b, c in zip(v15, v2)]
    L = []
    L.append('# 交叉比對 v1：v2 / v15 判準與 goodset\n')
    L.append(f'- X 樣本（雙評分成功）：{len(x)} 間')
    L.append(f'- Y 累積紀錄：{len([z for z in ylog if z.get("state") == "ok"])} 筆合格評分 / '
             f'{len(ylog)} 筆執行紀錄')
    L.append('')

    L.append('## 1. mx 分佈（同批幀、兩個打分器）\n')
    L.append('| 打分器 | P25 | P50 | P75 | P90 | 均值 | >0 間數 |')
    L.append('|--------|-----|-----|-----|-----|------|---------|')
    for nm, vs in (('v2', v2), ('v15', v15)):
        L.append(f'| {nm} | {pct(vs,.25):.3f} | {pct(vs,.5):.3f} | {pct(vs,.75):.3f} | '
                 f'{pct(vs,.9):.3f} | {st.mean(vs):.3f} | {sum(1 for v in vs if v > 0)} |')
    L.append('')

    L.append('## 2. 一致性\n')
    sp = spearman(v2, v15)
    L.append(f'- Spearman 排序相關：{sp:.3f}' if sp is not None else '- Spearman：樣本不足')
    L.append(f'- Δmx（v15−v2）：中位 {st.median(d):+.3f}｜均值 {st.mean(d):+.3f}｜'
             f'上修 {sum(1 for t in d if t > 0.05)} 間｜下修 {sum(1 for t in d if t < -0.05)} 間｜'
             f'持平 {sum(1 for t in d if abs(t) <= 0.05)} 間')
    both = sum(1 for r in x if r['v2']['pass'] and r['v15']['pass'])
    o15 = sum(1 for r in x if r['v15']['pass'] and not r['v2']['pass'])
    o2 = sum(1 for r in x if r['v2']['pass'] and not r['v15']['pass'])
    non = sum(1 for r in x if not r['v2']['pass'] and not r['v15']['pass'])
    L.append(f'- 合格混淆矩陣（三段皆 >0 的舊定義）：雙合格 {both}｜僅 v15 {o15}｜僅 v2 {o2}｜雙不合格 {non}')
    L.append('')

    L.append('## 3. 高分歧個案（Δmx 絕對值前 12）\n')
    L.append('| 房間 | v2 mx | v15 mx | Δ | v15 sh/be/le |')
    L.append('|------|-------|--------|---|--------------|')
    for r in sorted(x, key=lambda z: -abs(z['v15']['mx'] - z['v2']['mx']))[:12]:
        b, c = r['15'] if False else r['v15'], r['v2']
        L.append(f"| {r['name']} | {c['mx']:.3f} | {b['mx']:.3f} | {b['mx']-c['mx']:+.3f} | "
                 f"{b['shoulder']:.2f}/{b['belly']:.2f}/{b['leg']:.2f} |")
    L.append('')

    L.append('## 4. 17 間 goodset 舊分數落在 X 分佈的哪個位置\n')
    L.append('| 房間 | 舊 mx | 在 X 的 v2 百分位 | 狀態 |')
    L.append('|------|-------|------------------|------|')
    for r in rooms:
        m = r.get('mx') or 0
        rank = sum(1 for v in v2 if v < m)
        L.append(f"| {r.get('name')} | {m:.3f} | {rank/len(v2)*100:.0f}% | "
                 f"{'Y 已重算' if any(z.get('state')=='ok' and z.get('rid')==str(r.get('rid')) for z in ylog) else '等復播'} |")
    L.append('')

    ok_y = [z for z in ylog if z.get('state') == 'ok']
    L.append('## 5. Y 復播樣本（v2 vs v15 vs 舊值）\n')
    if ok_y:
        L.append('| 時間 | 房間 | 舊 mx | v2 mx | v15 mx | Δv15−舊 | v15 合格 |')
        L.append('|------|------|-------|-------|--------|---------|----------|')
        for z in ok_y[-15:]:
            L.append(f"| {z['ts'][:16]} | {z['name']} | {z.get('old',{}).get('mx')} | "
                     f"{z['v2']['mx']:.3f} | {z['v15']['mx']:.3f} | {z['delta_mx']:+.3f} | {'✓' if z['v15']['pass'] else '✗'} |")
    else:
        L.append('_目前 0 筆：17 間在此時段全數下播，掛鉤已就位（每小時 :17），復播後自動累積。_')
    L.append('')

    L.append('## 6. 結論與待驗\n')
    L.append('- v15 與 v2 在同一批幀上的排序相關與偏移，見第 2 節；分歧集中在哪類畫面，見第 3 節（建議人工抽看對應標註幀再定案）。')
    L.append('- 17 間的分數重算仍待復播（第 5 節），Y 掛鉤會自動補齊，無需再手動發起。')
    L.append('- 舊判準「三段皆 >0」在服飾帶貨池中合格率極低，若要作真實篩選，需改用 mx 門檻或分段權重，待使用者定案。')

    os.makedirs(os.path.dirname(p2(a.md)), exist_ok=True)
    open(p2(a.md), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print(f'DONE -> {a.md}', flush=True)
    print(f'x={len(x)} spearman={sp and round(sp,3)} pass15={sum(1 for r in x if r["v15"]["pass"])}')


if __name__ == '__main__':
    main()
