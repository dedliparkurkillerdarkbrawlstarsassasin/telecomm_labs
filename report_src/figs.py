"""Все рисунки для Word-отчёта (PNG, 200 dpi)."""
import csv
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

R = Path(__file__).parent
D, IMG = R / "data", R / "img"
BENCH = Path("/Users/tesk/Desktop/telecomm/new/task1/results/bench.csv")

plt.rcParams.update({
    "font.family": "Arial", "font.size": 10, "axes.edgecolor": "#9c9c9c",
    "axes.labelcolor": "#333333", "xtick.color": "#555555", "ytick.color": "#555555",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#e7e7e7", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 200, "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.12,
})
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, MUTED = "#1a1a1a", "#6b6b6b"
NAVY, TEAL, SLATE = "#1f3a5f", "#0f766e", "#475569"


def rd(name):
    return list(csv.DictReader(open(D / name)))


def ru(x, d=1):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def save(fig, name):
    fig.savefig(IMG / name, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- 1. время генерации
rows = list(csv.DictReader(open(BENCH)))
SER = [("generate_calls", "generate_calls (исходная)", C[0]),
       ("generate_calls_2", "generate_calls_2 (исходная)", C[1]),
       ("generate_calls_3", "generate_calls_3 (исходная)", C[2]),
       ("generate_calls_arr", "generate_calls_arr (новая)", C[3])]
XS = [50_000, 100_000, 200_000, 500_000, 1_000_000]
fig, ax = plt.subplots(figsize=(8.6, 4.6))
for key, name, col in SER:
    pts = sorted((int(r["n_calls"]), float(r["gen_ms"]) / 1000) for r in rows if r["proc_name"] == key)
    x, y = zip(*pts)
    ax.plot(x, y, color=col, lw=2, marker="o", ms=6, mec="white", mew=1.5, zorder=3)
    last = pts[-1]
    if last[0] < XS[-1]:
        pc = sum(t / n for n, t in pts) / len(pts)
        ex = [last] + [(n, pc * n) for n in XS if n > last[0]]
        ex_x, ex_y = zip(*ex)
        ax.plot(ex_x, ex_y, color=col, lw=2, ls=(0, (4, 3)), zorder=2)
        ax.plot(ex_x[1:], ex_y[1:], ls="none", marker="o", ms=6, mfc="white", mec=col, mew=1.8, zorder=3)
        last = ex[-1]
    val = f"≈ {ru(last[1] / 60)} мин" if last[1] > 120 else f"{ru(last[1], 2)} с"
    dy = {"generate_calls": 11, "generate_calls_2": -13}.get(key, 0)
    ax.annotate(f"{name}\n{val} на 1 млн" + (" (расчёт)" if key in ("generate_calls", "generate_calls_2") else ""),
                (last[0], last[1]), xytext=(10, dy), textcoords="offset points", va="center",
                fontsize=8.5, color=INK)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks(XS, ["50 тыс.", "100 тыс.", "200 тыс.", "500 тыс.", "1 млн"])
ax.minorticks_off()
yt = [0.1, 1, 10, 100, 1000]
ax.set_yticks(yt, ["0,1 с", "1 с", "10 с", "100 с", "1000 с"])
ax.set_xlabel("Число звонков"); ax.set_ylabel("Время генерации")
ax.set_xlim(40_000, 1_250_000)
ax.text(0, -0.2, "Пунктир и пустые точки — расчёт по среднему времени на звонок (время растёт линейно), не замер.",
        transform=ax.transAxes, fontsize=8, color=MUTED)
save(fig, "t1_time.png")

# ---------------------------------------------------------------- 2. мкс на звонок
per = {}
for key, *_ in SER:
    v = [float(r["gen_ms"]) * 1000 / int(r["n_calls"]) for r in rows if r["proc_name"] == key]
    per[key] = sum(v) / len(v)
fig, ax = plt.subplots(figsize=(8.6, 2.9))
keys = [k for k, *_ in SER][::-1]
bars = ax.barh(range(4), [per[k] for k in keys], color=[dict((k, c) for k, _, c in SER)[k] for k in keys],
               height=0.55, zorder=3)
ax.set_yticks(range(4), [dict((k, n) for k, n, _ in SER)[k] for k in keys])
ax.set_xscale("log"); ax.minorticks_off()
ax.set_xticks([1, 10, 100, 1000, 10000], ["1", "10", "100", "1 000", "10 000"])
ax.set_xlim(1, 20000)
ax.set_xlabel("Время на один звонок, мкс (логарифмическая шкала)")
ax.grid(axis="y", visible=False)
base = per["generate_calls_arr"]
for i, k in enumerate(keys):
    ax.text(per[k] * 1.12, i, f"{ru(per[k])} мкс  ·  ×{ru(per[k] / base, 0)}", va="center", fontsize=9, color=INK)
save(fig, "t1_percall.png")


# ---------------------------------------------------------------- рисовалка схем
def box(ax, x, y, w, h, title, lines=(), color=NAVY, fs=8.2, title_fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                fc="white", ec=color, lw=1.4, zorder=2))
    th = 0.36
    ax.add_patch(FancyBboxPatch((x, y + h - th), w, th, boxstyle="round,pad=0,rounding_size=0.08",
                                fc=color, ec=color, lw=1.4, zorder=3))
    ax.text(x + w / 2, y + h - th / 2, title, ha="center", va="center", color="white",
            fontsize=title_fs, weight="bold", zorder=4)
    for i, ln in enumerate(lines):
        ax.text(x + 0.1, y + h - th - 0.23 - i * 0.25, ln, fontsize=fs, color=INK, va="center", zorder=4,
                family="Menlo" if ln[:1] != " " else "Arial")
    return (x, y, w, h)


def arrow(ax, p, q, text="", color="#888888", rad=0.0, ls="-", lo=(0, 0.08)):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=11, color=color, lw=1.2,
                                 connectionstyle=f"arc3,rad={rad}", ls=ls, zorder=1))
    if text:
        ax.text((p[0] + q[0]) / 2 + lo[0], (p[1] + q[1]) / 2 + lo[1], text, fontsize=7.5, color=MUTED, ha="center")


# ---------------------------------------------------------------- 3. схема БД (задания 1–4)
fig, ax = plt.subplots(figsize=(10, 6.3))
ax.set_xlim(0, 14); ax.set_ylim(0, 8.8); ax.axis("off")
tar = box(ax, 0.2, 6.3, 2.9, 1.95, "tariffs", ["tariff PK", "month_fee", "minutes", "min_fee"], SLATE)
cus = box(ax, 4.0, 5.0, 3.3, 3.5, "cust", ["cust_id PK", "cname, gender", "origin, dob", "tariff FK",
                                            "period_start  (зад. 2)", "balance       (зад. 2)"], NAVY)
cal = box(ax, 8.4, 6.0, 2.9, 2.45, "calls", ["call_id PK", "cust_from FK", "cust_to FK", "call_time",
                                              "duration"], SLATE)
tot = box(ax, 11.6, 6.0, 2.3, 2.45, "cust_call_totals", ["cust_id PK/FK", "calls_out/in", "minutes_out/in",
                                                         "total_charge"], C[0], fs=7.6, title_fs=8.2)
pay = box(ax, 0.2, 2.7, 2.9, 2.2, "payments", ["id_payment PK", "cust_id FK", "pay_time", "amount"], TEAL)
bh = box(ax, 0.2, 0.1, 2.9, 2.3, "balance_history", ["cust_id, period_start PK", "month_fee, minutes",
                                                     "paid, balance_after", "debt"], TEAL, fs=7.6)
av = box(ax, 4.4, 1.2, 2.9, 2.2, "cust_attr_value", ["cust_id FK", "attr_id FK", "value", "updated_at"],
         "#6a4ce2")
at = box(ax, 8.4, 1.2, 2.9, 2.2, "cust_attr", ["attr_id PK", "attr_name UQ", "data_type", "descr"], "#6a4ce2")
ag = box(ax, 11.6, 1.2, 2.3, 2.2, "age_groups", ["group_no PK", "label", "age_from", "age_to"], "#b45309",
         fs=7.8)
arrow(ax, (4.0, 7.3), (3.1, 7.3), "N : 1")
arrow(ax, (8.4, 7.3), (7.3, 7.3), "N : 1 (×2)")
arrow(ax, (11.6, 7.3), (11.3, 7.3), "")
ax.text(11.45, 5.6, "1 : 1 с cust", fontsize=7.5, color=MUTED, ha="center")
arrow(ax, (3.1, 3.8), (4.0, 5.6), "N : 1", lo=(0.4, -0.15))
arrow(ax, (3.1, 1.5), (4.3, 5.0), "N : 1", lo=(0.25, -0.3))
arrow(ax, (5.85, 3.4), (5.85, 5.0), "N : 1", lo=(0.35, 0))
arrow(ax, (8.4, 2.3), (7.3, 2.3), "N : 1")
leg = [(SLATE, "из дампа курса"), (C[0], "задание 1"), (TEAL, "задание 2"), ("#6a4ce2", "задание 3"),
       ("#b45309", "задание 4")]
for i, (col, t) in enumerate(leg):
    ax.add_patch(FancyBboxPatch((8.5 + (i % 3) * 1.85, 4.85 - (i // 3) * 0.42), 0.28, 0.22,
                                boxstyle="round,pad=0,rounding_size=0.04", fc=col, ec=col))
    ax.text(8.88 + (i % 3) * 1.85, 4.96 - (i // 3) * 0.42, t, fontsize=8, va="center", color=INK)
ax.text(12.75, 0.75, "+ представления v_var_*", fontsize=7.5, color=MUTED, ha="center")
save(fig, "schema_db.png")

# ---------------------------------------------------------------- 4. блок-схема balance_calc
fig, ax = plt.subplots(figsize=(8.2, 8.4))
ax.set_xlim(0, 11); ax.set_ylim(0, 12); ax.axis("off")


def step(x, y, w, h, text, fc="#eef4fb", ec=NAVY, shape="round"):
    if shape == "diamond":
        from matplotlib.patches import Polygon
        ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y + h), (x + w, y + h / 2), (x + w / 2, y)],
                             fc="#fff7e6", ec="#b45309", lw=1.3, zorder=2))
    else:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.25" if shape == "pill"
                                    else "round,pad=0,rounding_size=0.1", fc=fc, ec=ec, lw=1.3, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.6, color=INK, zorder=3, wrap=True)


step(3, 11.1, 4, 0.7, "CALL balance_calc(p_cust_id, p_as_of)", fc=NAVY, ec=NAVY, shape="pill")
ax.texts[-1].set_color("white")
step(2.6, 9.85, 4.8, 0.8, "Прочитать абонента и тариф\n(SELECT … FOR UPDATE)")
step(2.6, 8.05, 4.8, 1.35, "Период завершён?\nperiod_start + 30 ≤ p_as_of", shape="diamond")
step(7.85, 8.2, 3.0, 1.05, "NOTICE: период не завершён,\nбаланс не меняется", fc="#f3f4f6", ec=SLATE)
step(2.6, 6.75, 4.8, 0.85, "Минуты исходящих звонков\nи платежи за период")
step(2.6, 5.45, 4.8, 0.85, "Начисление = month_fee +\nmax(минуты − пакет, 0) · min_fee")
step(2.6, 4.15, 4.8, 0.85, "Баланс = баланс + платежи − начисление\nДолг = max(−баланс, 0)")
step(2.6, 2.85, 4.8, 0.85, "Запись в balance_history,\nperiod_start += 30 дней")
step(2.6, 1.15, 4.8, 1.25, "Ещё один период\nзавершён?", shape="diamond")
step(3, 0.0, 4, 0.7, "UPDATE cust: balance, period_start", fc=TEAL, ec=TEAL, shape="pill")
ax.texts[-1].set_color("white")
for a, b in [((5, 11.1), (5, 10.65)), ((5, 9.85), (5, 9.4)), ((5, 8.05), (5, 7.6)), ((5, 6.75), (5, 6.3)),
             ((5, 5.45), (5, 5.0)), ((5, 4.15), (5, 3.7)), ((5, 2.85), (5, 2.4)), ((5, 1.15), (5, 0.7))]:
    arrow(ax, a, b, color=SLATE)
arrow(ax, (7.4, 8.72), (7.85, 8.72), color=SLATE)
ax.text(7.45, 8.85, "нет", fontsize=8, color="#b45309")
ax.text(5.12, 7.75, "да", fontsize=8, color="#b45309")
ax.text(5.12, 0.8, "нет", fontsize=8, color="#b45309")
ax.add_patch(FancyArrowPatch((2.6, 1.78), (2.6, 7.17), arrowstyle="-|>", mutation_scale=11, color="#b45309",
                             lw=1.2, connectionstyle="bar,fraction=-0.25"))
ax.text(1.3, 4.5, "да", fontsize=8, color="#b45309")
save(fig, "flow_balance.png")

# ---------------------------------------------------------------- 5. история баланса абонента 28282
h = rd("hist28282.csv")
fig, ax = plt.subplots(figsize=(8.6, 3.8))
xs = range(len(h))
charge = [float(r["month_fee"]) + float(r["over_charge"]) for r in h]
paid = [float(r["paid"]) for r in h]
bal = [float(r["balance_after"]) for r in h]
w = 0.38
ax.bar([i - w / 2 - 0.01 for i in xs], charge, w, color=C[0], label="Начислено", zorder=3)
ax.bar([i + w / 2 + 0.01 for i in xs], paid, w, color=C[2], label="Оплачено", zorder=3)
ax.set_ylabel("Руб. за период")
ax.set_xticks(list(xs), [str(i + 1) for i in xs], fontsize=8)
ax.set_xlabel("Номер 30-дневного периода (первый начинается 01.01.2022)")
ax.legend(loc="upper left", frameon=False, ncol=2, fontsize=8.5, bbox_to_anchor=(0, 1.13))
ax.grid(axis="x", visible=False)
save(fig, "t2_periods.png")

fig, ax = plt.subplots(figsize=(8.6, 2.6))
ax.axhline(0, color="#9c9c9c", lw=1)
ax.plot(list(xs), bal, color=C[6], lw=2, marker="o", ms=5.5, mec="white", mew=1.3, zorder=3)
ax.fill_between(list(xs), bal, 0, where=[b < 0 for b in bal], color=C[7], alpha=0.12, interpolate=True)
ax.set_ylabel("Баланс, руб.")
ax.set_xticks(list(xs), [str(i + 1) for i in xs], fontsize=8)
ax.set_xlabel("Номер 30-дневного периода")
ax.set_ylim(min(bal) * 1.25, max(bal) * 1.6 + 30)
for i in (0, 5, len(bal) - 1):
    ax.annotate(ru(bal[i], 0).replace("-", "−"), (i, bal[i]), xytext=(12, -2), textcoords="offset points",
                ha="left", fontsize=8, color=INK)
ax.text(0.99, 0.08, "закрашено — задолженность", transform=ax.transAxes, ha="right", fontsize=8, color=MUTED)
save(fig, "t2_balance.png")

# ---------------------------------------------------------------- 6. долги по тарифам
d = rd("debt.csv")
fig, axs = plt.subplots(1, 2, figsize=(8.6, 2.9))
names = [r["tariff"] for r in d]
share = [100 * int(r["debtors"]) / int(r["custs"]) for r in d]
debt = [float(r["total_debt"]) / 1e6 for r in d]
for ax, vals, title, fmt in [(axs[0], share, "Доля должников, %", lambda v: f"{ru(v)} %"),
                             (axs[1], debt, "Общая задолженность, млн руб.", lambda v: ru(v, 2))]:
    b = ax.bar(names, vals, color=C[0], width=0.55, zorder=3)
    ax.set_title(title, fontsize=9.5, color=INK, loc="left")
    ax.grid(axis="x", visible=False)
    for rect, v in zip(b, vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v, fmt(v), ha="center", va="bottom", fontsize=8.5)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
fig.tight_layout(w_pad=3)
save(fig, "t2_debt.png")

# ---------------------------------------------------------------- 7. EAV: идея
fig, ax = plt.subplots(figsize=(10, 2.9))
ax.set_xlim(0, 15.5); ax.set_ylim(0.3, 4.0); ax.axis("off")
box(ax, 0.1, 1.5, 3.0, 1.5, "cust (Entity)", ["cust_id = 28282", "cname = Aala", "tariff = Maxi"], NAVY)
box(ax, 3.9, 0.45, 4.0, 3.3, "cust_attr_value (Value)",
    ["28282 · city    · Kazan", "28282 · device  · tablet", "28282 · data_gb · 50",
     "28282 · contract_date ·", "        2019-05-31", "28282 · roaming · true", "…"], "#6a4ce2", fs=7.6,
    title_fs=8.4)
box(ax, 8.6, 2.05, 2.6, 1.7, "cust_attr (Attribute)", ["city · text", "data_gb · integer", "roaming · boolean"],
    "#6a4ce2", fs=7.6, title_fs=8.2)
arrow(ax, (3.1, 2.25), (3.9, 2.25), color=SLATE)
arrow(ax, (8.6, 2.9), (7.9, 2.9), color=SLATE)
ax.add_patch(FancyBboxPatch((11.6, 0.45), 3.85, 1.55, boxstyle="round,pad=0,rounding_size=0.08", fc="#f8fafc",
                            ec=TEAL, lw=1.4))
ax.text(13.52, 1.75, "v_cust_attrs (crosstab)", ha="center", fontsize=8.6, weight="bold", color=TEAL)
for i, (hh, vv) in enumerate(zip(["cust_id", "city", "data_gb", "roaming"], ["28282", "Kazan", "50", "t"])):
    ax.text(11.75 + i * 0.9, 1.3, hh, fontsize=6.8, color=MUTED, family="Menlo")
    ax.text(11.75 + i * 0.9, 0.85, vv, fontsize=7.6, color=INK, family="Menlo")
arrow(ax, (7.9, 1.2), (11.6, 1.2), "строки → столбцы", color=TEAL)
save(fig, "t3_eav.png")

ef = rd("eav_fill.csv")
fig, ax = plt.subplots(figsize=(8.6, 2.5))
names = [r["attr_name"] for r in ef][::-1]
vals = [100 * int(r["count"]) / 25893 for r in ef][::-1]
b = ax.barh(names, vals, color=C[6], height=0.55, zorder=3)
for rect, v, r in zip(b, vals, ef[::-1]):
    ax.text(v + 1, rect.get_y() + rect.get_height() / 2, f"{ru(v)} %  ({ru(int(r['count']), 0)})",
            va="center", fontsize=8.5)
ax.set_xlim(0, 112); ax.set_xlabel("Доля абонентов с заполненным атрибутом, %")
ax.grid(axis="y", visible=False)
save(fig, "t3_fill.png")

# ---------------------------------------------------------------- 8. ряды задания 4
o = rd("origin.csv")[:15]
fig, ax = plt.subplots(figsize=(8.6, 4.2))
names = [r["origin"] for r in o][::-1]
b = ax.barh(names, [int(r["n_i"]) for r in o][::-1], color=C[0], height=0.62, zorder=3)
for rect, r in zip(b, o[::-1]):
    ax.text(rect.get_width() + 60, rect.get_y() + rect.get_height() / 2,
            f"{ru(float(r['w_i']), 2)} %   накоп. {ru(float(r['cum_w']))} %", va="center", fontsize=8)
ax.set_xlim(0, 8300); ax.set_xlabel("Число абонентов (n_i)")
ax.grid(axis="y", visible=False)
save(fig, "t4_origin.png")

a = rd("age.csv")
fig, ax = plt.subplots(figsize=(8.6, 3.2))
b = ax.bar([r["age_group"] for r in a], [int(r["n_i"]) for r in a], color=C[2], width=0.6, zorder=3)
for rect, r in zip(b, a):
    ax.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 60,
            f"{ru(int(r['n_i']), 0)}\n{ru(float(r['w_i']), 2)} %", ha="center", va="bottom", fontsize=8.3)
ax.set_ylim(0, 6900); ax.set_ylabel("Число абонентов")
ax.grid(axis="x", visible=False)
save(fig, "t4_age.png")

du = rd("dur.csv")
fig, ax = plt.subplots(figsize=(8.6, 3.4))
lo = [float(r["midpoint"]) - 0.5 for r in du]
n = [int(r["n_i"]) for r in du]
ax.bar([x + 0.5 for x in lo], n, width=0.94, color=C[3], zorder=3, label="Частота n_i")
mu, sd, N = 13.512, math.sqrt(1.47), sum(n)
xx = [8 + i * 0.05 for i in range(221)]
ax.plot(xx, [N * math.exp(-((x - mu) ** 2) / (2 * sd * sd)) / (sd * math.sqrt(2 * math.pi)) for x in xx],
        color=INK, lw=1.4, ls=(0, (4, 2)), label="Нормальное приближение (μ = 13,51; σ = 1,21)", zorder=4)
ax.set_xticks(range(8, 20)); ax.set_xlabel("Средняя длительность исходящего звонка абонента, мин")
ax.set_ylabel("Число абонентов")
ax.legend(frameon=False, fontsize=8.5, loc="upper left")
ax.grid(axis="x", visible=False)
save(fig, "t4_duration.png")

# ---------------------------------------------------------------- 9. архитектура приложения
fig, ax = plt.subplots(figsize=(10, 3.3))
ax.set_xlim(0, 15); ax.set_ylim(0.6, 4.6); ax.axis("off")
box(ax, 0.1, 0.9, 3.2, 2.8, "Браузер", ["static/index.html", " SVG-схема сети", " редактор параметров",
                                        " результаты, история"], C[0])
box(ax, 4.4, 0.9, 3.2, 2.8, "app.py", ["http.server + REST", " /api/network, /node", " /link, /sub, /speed",
                                       " /generate, /calculate"], NAVY)
box(ax, 8.7, 2.45, 3.0, 1.95, "netcalc", ["model.py — ЛП", "topology.py"], TEAL)
box(ax, 8.7, 1.25, 3.0, 0.95, "SciPy HiGHS", ["linprog('highs')"], SLATE)
box(ax, 12.3, 0.9, 2.6, 2.8, "PostgreSQL", ["net_node", "net_link", "net_sub", "net_calc", "cust, tariffs"],
    "#b45309", fs=7.8)
arrow(ax, (3.3, 2.5), (4.4, 2.5), "JSON", color=SLATE)
arrow(ax, (4.4, 1.9), (3.3, 1.9), "", color=SLATE)
arrow(ax, (7.6, 3.1), (8.7, 3.4), "", color=SLATE)
arrow(ax, (10.2, 2.45), (10.2, 2.2), "", color=SLATE)
arrow(ax, (7.6, 1.0), (12.3, 1.0), "psycopg", color=SLATE, lo=(0, -0.3))
save(fig, "t5_arch.png")

# ---------------------------------------------------------------- 10. схема модели ЛП
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.set_xlim(0, 15); ax.set_ylim(-0.7, 6.6); ax.axis("off")


def node(x, y, label, col, shape="o", r=0.38):
    if shape == "h":
        from matplotlib.patches import RegularPolygon
        ax.add_patch(RegularPolygon((x, y), 6, radius=r, fc=col, ec="white", lw=1.5, zorder=3))
    elif shape == "s":
        ax.add_patch(FancyBboxPatch((x - r, y - r * 0.75), 2 * r, 1.5 * r, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc=col, ec="white", lw=1.5, zorder=3))
    else:
        ax.add_patch(plt.Circle((x, y), r * 0.9, fc=col, ec="white", lw=1.5, zorder=3))
    ax.text(x, y, label, ha="center", va="center", color="white", fontsize=9, weight="bold", zorder=4)


def edge(p, q, label="", col="#94a3b8", ls="-", off=(0, 0.12)):
    ax.plot([p[0], q[0]], [p[1], q[1]], color=col, lw=2, ls=ls, zorder=1)
    if label:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], label, fontsize=8.3, color=INK,
                ha="center", bbox=dict(fc="white", ec="none", pad=0.6), zorder=2)


ax.add_patch(FancyBboxPatch((6.2, 5.75), 2.6, 0.62, boxstyle="round,pad=0,rounding_size=0.3", fc="#eef2ff",
                            ec="#c7d2fe"))
ax.text(7.5, 6.06, "Интернет", ha="center", va="center", fontsize=9.5, color="#3730a3")
G = [(4.2, 4.6), (10.8, 4.6)]
Cc = [(2.6, 2.9), (6.0, 2.9), (9.0, 2.9), (12.4, 2.9)]
A = [(1.8, 1.0), (4.6, 1.0), (7.5, 1.0), (10.4, 1.0), (13.2, 1.0)]
edge((7.5, 5.75), G[0], r"$u_1 \leq \mathrm{uplink}_1$", C[1], "--", (-0.3, 0.12))
edge((7.5, 5.75), G[1], r"$u_2 \leq \mathrm{uplink}_2$", C[1], "--", (0.3, 0.12))
for e in [(G[0], Cc[0]), (G[0], Cc[1]), (G[1], Cc[2]), (G[1], Cc[3]), (Cc[0], Cc[1]), (Cc[1], Cc[2]), (Cc[2], Cc[3]),
          (Cc[0], A[0]), (Cc[0], A[1]), (Cc[1], A[1]), (Cc[1], A[2]), (Cc[2], A[2]), (Cc[2], A[3]), (Cc[3], A[3]),
          (Cc[3], A[4])]:
    edge(*e)
edge(Cc[1], Cc[2], r"$f_{23} + f_{32} \leq c_{23}$", "#94a3b8", off=(0, 0.2))
for i, (x, y) in enumerate(G):
    node(x, y, f"G{i + 1}", "#1d4ed8", "h")
for i, (x, y) in enumerate(Cc):
    node(x, y, f"C{i + 1}", SLATE)
for i, (x, y) in enumerate(A):
    node(x, y, f"A{i + 1}", TEAL, "s")
    for k in (-0.35, 0, 0.35):
        ax.plot([x, x + k], [y - 0.3, y - 0.75], color="#cbd5e1", lw=1, zorder=0)
        ax.add_patch(plt.Circle((x + k, y - 0.82), 0.09, fc="#94a3b8", ec="none"))
ax.text(7.5, -0.45, r"абоненты:  $\mathrm{min}_s \leq y_s \leq \mathrm{max}_s$", ha="center", fontsize=8.6, color=INK)
ax.text(13.0, 4.55, r"узел $v$:  вход $\leq S_v$" + "\n" + r"вход = выход + $\sum y_s$", fontsize=8.6, color=INK, va="center",
        bbox=dict(fc="#f8fafc", ec="#cbd5e1", boxstyle="round,pad=0.35"))
save(fig, "t5_model.png")

print(sorted(p.name for p in IMG.iterdir()))
