"""Генератор случайной трёхуровневой СПД.

Уровни: шлюзы (выход в Интернет) → транзитные узлы → узлы доступа.
Правила соединения подобраны так, чтобы средняя степень узла была около 3,
а сеть оставалась связной:
  * транзитные узлы соединены в цепочку (по горизонтали);
  * каждый шлюз соединён с двумя ближайшими транзитными узлами;
  * каждый узел доступа соединён с двумя транзитными узлами (резервирование).
Пропускные способности — случайные, кратные 50 Мбит/с, в типичных для уровня пределах.
"""

from __future__ import annotations

import random

WIDTH = 1000
Y = {"gateway": 70, "core": 250, "access": 430}


def _cap(rng, lo, hi, step=50):
    return rng.randrange(lo, hi + step, step)


def _xs(n, rng, jitter=15):
    if n == 1:
        return [WIDTH / 2]
    gap = (WIDTH - 120) / (n - 1)
    return [60 + i * gap + rng.uniform(-jitter, jitter) for i in range(n)]


def generate(n_gateways=3, n_core=8, n_access=12, seed=None) -> dict:
    if n_gateways < 1 or n_core < 2 or n_access < 1:
        raise ValueError("Нужно минимум 1 шлюз, 2 транзитных узла и 1 узел доступа")
    rng = random.Random(seed)
    nodes, links = [], set()
    nid = 0

    def add(kind, name, x, cap, uplink=None):
        nonlocal nid
        nid += 1
        nodes.append({"id": nid, "name": name, "kind": kind, "capacity": cap,
                      "uplink": uplink, "x": round(x, 1), "y": Y[kind] + rng.uniform(-12, 12)})
        return nid

    gws = [add("gateway", f"G{i + 1}", x, _cap(rng, 2000, 4000, 500), _cap(rng, 800, 2000, 100))
           for i, x in enumerate(_xs(n_gateways, rng))]
    cores = [add("core", f"C{i + 1}", x, _cap(rng, 1500, 3000, 250))
             for i, x in enumerate(_xs(n_core, rng))]
    accs = [add("access", f"A{i + 1}", x, _cap(rng, 300, 800))
            for i, x in enumerate(_xs(n_access, rng))]
    pos = {n["id"]: n["x"] for n in nodes}

    def nearest(x, pool, k):
        return sorted(pool, key=lambda c: abs(pos[c] - x))[:k]

    caps = {}

    def link(a, b, cap):
        key = (min(a, b), max(a, b))
        if key not in links:
            links.add(key)
            caps[key] = cap

    for a, b in zip(cores, cores[1:]):
        link(a, b, _cap(rng, 400, 1000))
    for g in gws:
        for c in nearest(pos[g], cores, 2):
            link(g, c, _cap(rng, 600, 1500))
    for a in accs:
        # ближайший транзитный узел и случайный из трёх следующих — сеть не получается
        # слишком «регулярной»
        near = nearest(pos[a], cores, 4)
        second = rng.choice(near[1:]) if len(near) > 1 else near[0]
        link(a, near[0], _cap(rng, 150, 500))
        link(a, second, _cap(rng, 150, 500))

    return {
        "nodes": nodes,
        "links": [{"id": i + 1, "a": a, "b": b, "capacity": caps[(a, b)]}
                  for i, (a, b) in enumerate(sorted(links))],
    }
