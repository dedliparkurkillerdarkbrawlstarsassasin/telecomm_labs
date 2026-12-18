"""Оценка пропускной способности СПД методами линейного программирования.

Сеть: узлы (шлюзы, транзитные, узлы доступа), неориентированные линии, абоненты
на узлах доступа. Весь трафик идёт из Интернета через шлюзы к абонентам, поэтому
достаточно однопродуктовой потоковой модели: любой допустимый поток раскладывается
на пути «Интернет → шлюз → … → узел доступа → абонент».

Переменные (Мбит/с):
    u_g          — входящий трафик из Интернета в шлюз g;
    f_ab, f_ba   — поток по линии (a, b) в каждом направлении;
    y_s          — скорость, которую получает абонент s.

Ограничения:
    0 <= u_g <= uplink_g                       внешний канал шлюза
    f_ab + f_ba <= c_ab                        пропускная способность линии
    u_v + sum(f_*v) <= S_v                     производительность узла (всё, что через него проходит)
    u_v + sum(f_*v) - sum(f_v*) - sum(y_s at v) = 0      баланс узла
    lo_s <= y_s <= max_s                       lo_s — договорный минимум (если учитывается) или 0

Оценки:
    * максимальный суммарный поток:   max sum(y_s);
    * оптимистическая:  для каждого абонента отдельно max y_s (остальные получают
      только договорный минимум); оценка сети — минимум этих величин;
    * реалистическая:   все абоненты активны одновременно, max k при y_s >= k * max_s,
      то есть каждому гарантируется одна и та же доля его тарифной скорости.
      Затем при найденном k максимизируется суммарный поток — по нему показывается
      загрузка линий и узлов, а насыщенные элементы — узкие места сети.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, hstack, lil_matrix, vstack

EPS = 1e-6


@dataclass
class _LP:
    """Матрицы задачи, общие для всех оценок; меняются только цель и границы y."""

    n_var: int
    gw_idx: dict          # node_id -> индекс u_g
    link_idx: dict        # link_id -> (индекс f_ab, индекс f_ba)
    sub_idx: dict         # cust_id -> индекс y_s
    A_ub: object
    b_ub: np.ndarray
    A_eq: object
    b_eq: np.ndarray
    bounds: list


def _build(net: dict, use_min: bool) -> _LP:
    nodes = {n["id"]: n for n in net["nodes"]}
    links, subs = net["links"], net["subs"]

    idx = 0
    gw_idx = {}
    for nid, n in nodes.items():
        if n["kind"] == "gateway":
            gw_idx[nid] = idx
            idx += 1
    link_idx = {}
    for l in links:
        link_idx[l["id"]] = (idx, idx + 1)
        idx += 2
    sub_idx = {}
    for s in subs:
        sub_idx[s["cust_id"]] = idx
        idx += 1
    n_var = idx

    bounds = [(0, None)] * n_var
    for nid, i in gw_idx.items():
        bounds[i] = (0, float(nodes[nid]["uplink"]))
    for s in subs:
        lo = float(s["min"]) if use_min else 0.0
        bounds[sub_idx[s["cust_id"]]] = (lo, float(s["max"]))

    node_list = list(nodes)
    row_of = {nid: r for r, nid in enumerate(node_list)}

    # Неравенства: линии, затем узлы.
    A_ub = lil_matrix((len(links) + len(node_list), n_var))
    b_ub = np.zeros(len(links) + len(node_list))
    for r, l in enumerate(links):
        i_ab, i_ba = link_idx[l["id"]]
        A_ub[r, i_ab] = 1
        A_ub[r, i_ba] = 1
        b_ub[r] = float(l["capacity"])
    base = len(links)

    # Равенства: баланс узлов.
    A_eq = lil_matrix((len(node_list), n_var))
    b_eq = np.zeros(len(node_list))

    for nid, i in gw_idx.items():
        A_ub[base + row_of[nid], i] = 1          # вход из Интернета проходит через шлюз
        A_eq[row_of[nid], i] = 1
    for l in links:
        a, b = l["a"], l["b"]
        i_ab, i_ba = link_idx[l["id"]]
        # f_ab входит в b, f_ba входит в a
        A_ub[base + row_of[b], i_ab] = 1
        A_ub[base + row_of[a], i_ba] = 1
        A_eq[row_of[b], i_ab] += 1
        A_eq[row_of[a], i_ab] -= 1
        A_eq[row_of[a], i_ba] += 1
        A_eq[row_of[b], i_ba] -= 1
    for nid in node_list:
        b_ub[base + row_of[nid]] = float(nodes[nid]["capacity"])
    for s in subs:
        A_eq[row_of[s["node_id"]], sub_idx[s["cust_id"]]] = -1

    return _LP(n_var, gw_idx, link_idx, sub_idx,
               A_ub.tocsr(), b_ub, A_eq.tocsr(), b_eq, bounds)


def _solve(lp: _LP, c, bounds=None, A_ub=None, b_ub=None):
    res = linprog(
        c,
        A_ub=lp.A_ub if A_ub is None else A_ub,
        b_ub=lp.b_ub if b_ub is None else b_ub,
        A_eq=lp.A_eq, b_eq=lp.b_eq,
        bounds=lp.bounds if bounds is None else bounds,
        method="highs",
    )
    return res


def _loads(net: dict, lp: _LP, x: np.ndarray) -> dict:
    """Потоки и загрузка линий/узлов для решения x."""
    nodes = {n["id"]: n for n in net["nodes"]}
    through = {nid: 0.0 for nid in nodes}
    for nid, i in lp.gw_idx.items():
        through[nid] += x[i]
    links = []
    for l in net["links"]:
        i_ab, i_ba = lp.link_idx[l["id"]]
        f_ab, f_ba = x[i_ab], x[i_ba]
        through[l["b"]] += f_ab
        through[l["a"]] += f_ba
        flow = f_ab + f_ba
        links.append({
            "id": l["id"],
            "flow": round(flow, 3),
            # направление преобладающего потока: +1 — от a к b, -1 — от b к a
            "dir": 1 if f_ab >= f_ba else -1,
            "util": round(flow / float(l["capacity"]), 4),
        })
    node_res = []
    for nid, n in nodes.items():
        item = {"id": nid, "through": round(through[nid], 3),
                "util": round(through[nid] / float(n["capacity"]), 4)}
        if nid in lp.gw_idx:
            u = x[lp.gw_idx[nid]]
            item["uplink_flow"] = round(u, 3)
            item["uplink_util"] = round(u / float(n["uplink"]), 4)
        node_res.append(item)
    return {"links": links, "nodes": node_res}


def _bottlenecks(net: dict, lp: _LP, res) -> list:
    """Узкие места реалистической оценки — ограничения с ненулевой двойственной оценкой.

    Двойственная оценка (теневая цена) показывает, насколько выросло бы k при увеличении
    ресурса на 1 Мбит/с. Ненулевая — значит, именно этот ресурс ограничивает k.
    Порядок строк A_ub: линии, затем узлы (как в _build); uplink шлюза — верхняя
    граница переменной u_g.
    """
    names = {n["id"]: n["name"] for n in net["nodes"]}
    tol = 1e-9
    dual = res.ineqlin.marginals
    upper = res.upper.marginals
    out = []
    for r, l in enumerate(net["links"]):
        if abs(dual[r]) > tol:
            out.append({"type": "link", "id": l["id"], "name": f"{names[l['a']]} — {names[l['b']]}",
                        "shadow": abs(dual[r])})
    base = len(net["links"])
    for r, nd in enumerate(net["nodes"]):
        if abs(dual[base + r]) > tol:
            out.append({"type": "node", "id": nd["id"], "name": f"узел {names[nd['id']]}",
                        "shadow": abs(dual[base + r])})
    for nid, i in lp.gw_idx.items():
        if abs(upper[i]) > tol:
            out.append({"type": "uplink", "id": nid, "name": f"канал {names[nid]} → Интернет",
                        "shadow": abs(upper[i])})
    # теневая цена в единицах «прирост k на 1 Мбит/с»; для наглядности — прирост k в %
    # на +100 Мбит/с ресурса
    for b in out:
        b["gain_per_100"] = round(b.pop("shadow") * 100 * 100, 3)
    return sorted(out, key=lambda b: -b["gain_per_100"])


def validate(net: dict) -> list[str]:
    """Проверка структуры сети; возвращает список проблем (пустой — всё в порядке)."""
    errs = []
    ids = {n["id"] for n in net["nodes"]}
    kinds = {n["id"]: n["kind"] for n in net["nodes"]}
    if not any(k == "gateway" for k in kinds.values()):
        errs.append("В сети нет ни одного шлюза")
    if not net["subs"]:
        errs.append("К сети не подключено ни одного абонента")
    for l in net["links"]:
        if l["a"] not in ids or l["b"] not in ids:
            errs.append(f"Линия {l['id']} ссылается на несуществующий узел")
    for s in net["subs"]:
        if s["node_id"] not in ids:
            errs.append(f"Абонент {s['cust_id']} подключён к несуществующему узлу")
        elif kinds[s["node_id"]] != "access":
            errs.append(f"Абонент {s['cust_id']} подключён не к узлу доступа")
        if float(s["min"]) > float(s["max"]):
            errs.append(f"У абонента {s['cust_id']} гарантированная скорость больше максимальной")
    return errs


def evaluate(net: dict, use_min: bool = True) -> dict:
    """Все оценки сети. net = {nodes, links, subs} (см. app.py: load_network)."""
    errs = validate(net)
    if errs:
        return {"status": "invalid", "errors": errs}

    lp = _build(net, use_min)
    subs = net["subs"]
    n = lp.n_var

    # 1. Максимальный суммарный поток (заодно проверка выполнимости договоров).
    c = np.zeros(n)
    for i in lp.sub_idx.values():
        c[i] = -1
    res = _solve(lp, c)
    if res.status == 2:
        return {
            "status": "infeasible",
            "errors": ["Договорные минимумы абонентов невыполнимы: сеть не может "
                       "одновременно обеспечить всем гарантированную скорость"],
        }
    if res.status != 0:
        return {"status": "error", "errors": [res.message]}
    max_total = -res.fun
    max_total_loads = _loads(net, lp, res.x)

    # 2. Оптимистическая: max y_s для каждого абонента по отдельности.
    per_sub = {}
    for s in subs:
        i = lp.sub_idx[s["cust_id"]]
        c = np.zeros(n)
        c[i] = -1
        r = _solve(lp, c)
        per_sub[s["cust_id"]] = {"optimistic": round(-r.fun, 3) if r.status == 0 else None}
    opt_vals = [v["optimistic"] for v in per_sub.values() if v["optimistic"] is not None]
    optimistic = min(opt_vals)
    opt_ratio = min(per_sub[s["cust_id"]]["optimistic"] / float(s["max"]) for s in subs)

    # 3. Реалистическая: max k, y_s >= k * max_s. Добавляем переменную k в конец.
    m_sub = len(subs)
    A_k = lil_matrix((m_sub, n + 1))
    for r, s in enumerate(subs):
        A_k[r, lp.sub_idx[s["cust_id"]]] = -1
        A_k[r, n] = float(s["max"])               # k*max_s - y_s <= 0
    A_ub = _hstack_zero(lp.A_ub)
    A_ub_k = vstack([A_ub, A_k.tocsr()]).tocsr()
    b_ub_k = np.concatenate([lp.b_ub, np.zeros(m_sub)])
    A_eq_k = _hstack_zero(lp.A_eq)
    bounds_k = lp.bounds + [(0, 1)]
    c = np.zeros(n + 1)
    c[n] = -1
    r = linprog(c, A_ub=A_ub_k, b_ub=b_ub_k, A_eq=A_eq_k, b_eq=lp.b_eq,
                bounds=bounds_k, method="highs")
    k = -r.fun

    # 3б. При найденном k — максимальный суммарный поток (распределение для графа).
    bounds_k2 = lp.bounds + [(max(k - EPS, 0), 1)]
    c = np.zeros(n + 1)
    for i in lp.sub_idx.values():
        c[i] = -1
    r2 = linprog(c, A_ub=A_ub_k, b_ub=b_ub_k, A_eq=A_eq_k, b_eq=lp.b_eq,
                 bounds=bounds_k2, method="highs")
    x_real = r2.x[:n]
    real_loads = _loads(net, lp, x_real)

    for s in subs:
        i = lp.sub_idx[s["cust_id"]]
        d = per_sub[s["cust_id"]]
        d["guaranteed"] = round(k * float(s["max"]), 3)
        d["realistic_flow"] = round(x_real[i], 3)
        d["max"] = float(s["max"])
        d["min"] = float(s["min"])
        d["min_ok"] = k * float(s["max"]) >= float(s["min"]) - EPS

    return {
        "status": "ok",
        "use_min": use_min,
        "max_total": round(max_total, 3),
        "demand_total": round(sum(float(s["max"]) for s in subs), 3),
        "optimistic": round(optimistic, 3),
        "optimistic_ratio": round(opt_ratio, 4),
        "realistic_k": round(k, 4),
        "realistic_total": round(float(sum(x_real[i] for i in lp.sub_idx.values())), 3),
        "subs": per_sub,
        "loads": real_loads,
        "loads_max_total": max_total_loads,
        "bottlenecks": _bottlenecks(net, lp, r),
    }


def _hstack_zero(M):
    """Добавить к матрице один нулевой столбец (под переменную k)."""
    return hstack([M, csr_matrix((M.shape[0], 1))]).tocsr()
