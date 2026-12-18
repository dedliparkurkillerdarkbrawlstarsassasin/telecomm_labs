"""Задание 1: график «время генерации от числа звонков» (SVG) по results/bench.csv.

Обе оси логарифмические: время растёт линейно от n, поэтому на log-log все процедуры —
параллельные прямые, а расстояние между ними — во сколько раз одна быстрее другой.
Запуск: python3 make_chart.py
"""

import csv
import math
from pathlib import Path

import sys
D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "results"
rows = list(csv.DictReader(open(D / "bench.csv")))

# порядок и цвета фиксированы (категориальная палитра, слоты 1–4)
SERIES = [
    ("generate_calls",     "generate_calls (исходная)",   "#257de0"),
    ("generate_calls_2",   "generate_calls_2 (исходная)", "#f47230"),
    ("generate_calls_3",   "generate_calls_3 (исходная)", "#00b894"),
    ("generate_calls_arr", "generate_calls_arr (новая)",  "#f2a600"),
]
data = {k: sorted((int(r["n_calls"]), float(r["gen_ms"]) / 1000) for r in rows if r["proc_name"] == k)
        for k, _, _ in SERIES}

W, H = 960, 500
L, R, T, B = 80, 300, 50, 75
xs = [50_000, 100_000, 200_000, 500_000, 1_000_000]
all_t = [t for v in data.values() for _, t in v]
# верхняя граница — с учётом расчётных точек на 1 млн
y_lo = 10 ** math.floor(math.log10(min(all_t)))
y_hi = 1.6 * (max(max(all_t), max(
    sum(t / n for n, t in v) / len(v) * xs[-1] for v in data.values() if v)))


def px(n):
    return L + (math.log10(n) - math.log10(xs[0])) / (math.log10(xs[-1]) - math.log10(xs[0])) * (W - L - R)


def py(t):
    return T + (math.log10(y_hi) - math.log10(t)) / (math.log10(y_hi) - math.log10(y_lo)) * (H - T - B)


def fmt_t(t):
    s = f"{t:g} с" if t >= 1 else f"{t * 1000:g} мс"
    return s.replace(".", ",")


out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
       'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
       f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
       f'<text x="{L}" y="26" font-size="16" font-weight="600" fill="#1a1a1a">'
       'Время генерации звонков, PostgreSQL 14 (обе оси логарифмические)</text>']

e = int(math.log10(y_lo))
while 10 ** e <= y_hi:  # подписи только на целых степенях 10
    y = py(10 ** e)
    out.append(f'<line x1="{L}" x2="{W - R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e7e7e7" stroke-width="1"/>')
    out.append(f'<text x="{L - 8}" y="{y + 4:.1f}" font-size="12" fill="#6b6b6b" text-anchor="end">{fmt_t(10 ** e)}</text>')
    e += 1
for n in xs:
    x = px(n)
    out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{H - B}" y2="{H - B + 5}" stroke="#9c9c9c"/>')
    lab = f"{n // 1000} тыс." if n < 1_000_000 else "1 млн"
    out.append(f'<text x="{x:.1f}" y="{H - B + 20}" font-size="12" fill="#6b6b6b" text-anchor="middle">{lab}</text>')
out.append(f'<line x1="{L}" x2="{W - R}" y1="{H - B}" y2="{H - B}" stroke="#9c9c9c"/>')
out.append(f'<text x="{(L + W - R) / 2}" y="{H - 30}" font-size="12" fill="#6b6b6b" text-anchor="middle">число звонков</text>')

label_y = []
# Для процедур, не замеренных на больших объёмах, — расчёт по среднему времени
# на звонок (время растёт линейно); такие точки рисуются пунктиром и пустыми кружками.
ext = {}
for key, _, _ in SERIES:
    pts = data[key]
    if pts and pts[-1][0] < xs[-1]:
        per_call = sum(t / n for n, t in pts) / len(pts)
        ext[key] = [pts[-1]] + [(n, per_call * n) for n in xs if n > pts[-1][0]]

all_t += [t for v in ext.values() for _, t in v]

for key, name, color in SERIES:
    pts = data[key]
    if not pts:
        continue
    d = " ".join(f"{'M' if i == 0 else 'L'}{px(n):.1f},{py(t):.1f}" for i, (n, t) in enumerate(pts))
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>')
    if key in ext:
        d = " ".join(f"{'M' if i == 0 else 'L'}{px(n):.1f},{py(t):.1f}" for i, (n, t) in enumerate(ext[key]))
        out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="5 4"/>')
        for n, t in ext[key][1:]:
            out.append(f'<circle cx="{px(n):.1f}" cy="{py(t):.1f}" r="4" fill="#ffffff" stroke="{color}" stroke-width="2"/>')
    for n, t in pts:
        out.append(f'<circle cx="{px(n):.1f}" cy="{py(t):.1f}" r="4.5" fill="{color}" stroke="#ffffff" stroke-width="2"/>')
    n, t = (ext[key] if key in ext else pts)[-1]
    y = py(t)
    for prev in label_y:                       # не дать подписям наложиться
        if abs(prev - y) < 32:
            y = prev + 32
    label_y.append(y)
    out.append(f'<line x1="{px(n) + 10:.1f}" x2="{px(n) + 24:.1f}" y1="{y - 4:.1f}" y2="{y - 4:.1f}" '
               f'stroke="{color}" stroke-width="3" stroke-linecap="round"/>')
    out.append(f'<text x="{px(n) + 30:.1f}" y="{y:.1f}" font-size="12" fill="#1a1a1a">{name}</text>')
    val = f"≈ {t / 60:.1f} мин".replace(".", ",") if t >= 120 else fmt_t(round(t, 2 if t < 10 else 0))
    out.append(f'<text x="{px(n) + 30:.1f}" y="{y + 15:.1f}" font-size="12" fill="#6b6b6b">'
               f'{val} на 1 млн{" (расчёт)" if key in ext else ""}</text>')

out.append(f'<text x="{L}" y="{H - 14}" font-size="11" fill="#6b6b6b">'
           'Пунктир и пустые точки — расчёт по среднему времени на звонок, не замер. '
           'Линии generate_calls и generate_calls_2 почти совпадают.</text>')

out.append("</svg>")
(D / "gen_time.svg").write_text("\n".join(out), encoding="utf-8")
print("results/gen_time.svg")
