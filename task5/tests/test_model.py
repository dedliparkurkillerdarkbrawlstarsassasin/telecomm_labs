"""Проверка модели на маленьких сетях, ответ для которых считается вручную.

Запуск:  .venv/bin/python -m unittest discover -s tests -v   (из каталога task5)
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from netcalc.model import evaluate  # noqa: E402
from netcalc.topology import generate  # noqa: E402


def node(i, kind, cap=1000, uplink=None):
    return {"id": i, "name": f"N{i}", "kind": kind, "capacity": cap,
            "uplink": uplink if kind == "gateway" else None}


def sub(cid, node_id, mx=50, mn=5):
    return {"cust_id": cid, "node_id": node_id, "max": mx, "min": mn}


def chain(link_cap=60, uplink=1000, access_cap=1000, mins=5):
    """Шлюз 1 — линия — узел доступа 2, на нём два абонента по 50 Мбит/с."""
    return {
        "nodes": [node(1, "gateway", uplink=uplink), node(2, "access", cap=access_cap)],
        "links": [{"id": 1, "a": 1, "b": 2, "capacity": link_cap}],
        "subs": [sub(101, 2, mn=mins), sub(102, 2, mn=mins)],
    }


class ChainTest(unittest.TestCase):
    def test_link_bottleneck(self):
        r = evaluate(chain())
        self.assertEqual(r["status"], "ok")
        self.assertAlmostEqual(r["max_total"], 60, places=3)
        # одному абоненту достаётся до 50 (его тариф), второй получает свой минимум 5
        self.assertAlmostEqual(r["optimistic"], 50, places=3)
        # оба одновременно: 2 * 50k <= 60  =>  k = 0.6, по 30 Мбит/с каждому
        self.assertAlmostEqual(r["realistic_k"], 0.6, places=4)
        self.assertAlmostEqual(r["subs"][101]["guaranteed"], 30, places=3)
        self.assertEqual(r["bottlenecks"][0]["type"], "link")

    def test_optimistic_limited_by_others_minimum(self):
        # линия 40: один абонент может получить 40 - 5 = 35 (второму оставляем минимум)
        r = evaluate(chain(link_cap=40))
        self.assertAlmostEqual(r["optimistic"], 35, places=3)
        # без учёта договорных минимумов — все 40
        r = evaluate(chain(link_cap=40), use_min=False)
        self.assertAlmostEqual(r["optimistic"], 40, places=3)

    def test_uplink_limit(self):
        r = evaluate(chain(uplink=20))
        self.assertAlmostEqual(r["max_total"], 20, places=3)
        self.assertAlmostEqual(r["realistic_k"], 0.2, places=4)
        self.assertTrue(any(b["type"] == "uplink" for b in r["bottlenecks"]))

    def test_node_capacity(self):
        r = evaluate(chain(access_cap=40))
        self.assertAlmostEqual(r["max_total"], 40, places=3)
        self.assertTrue(any(b["type"] == "node" for b in r["bottlenecks"]))

    def test_infeasible_contracts(self):
        r = evaluate(chain(mins=40))          # 40 + 40 > 60
        self.assertEqual(r["status"], "infeasible")

    def test_no_limits_hit(self):
        r = evaluate(chain(link_cap=1000))
        self.assertAlmostEqual(r["realistic_k"], 1.0, places=4)
        self.assertEqual(r["bottlenecks"], [])


class TwoPathsTest(unittest.TestCase):
    def test_parallel_paths_add_up(self):
        # Г1 — Т2 — Д4 и Г1 — Т3 — Д4, на последних линиях по 30: всего 60
        net = {
            "nodes": [node(1, "gateway", uplink=1000), node(2, "core"),
                      node(3, "core"), node(4, "access")],
            "links": [{"id": 1, "a": 1, "b": 2, "capacity": 100},
                      {"id": 2, "a": 1, "b": 3, "capacity": 100},
                      {"id": 3, "a": 2, "b": 4, "capacity": 30},
                      {"id": 4, "a": 3, "b": 4, "capacity": 30}],
            "subs": [sub(101, 4, mx=100, mn=0)],
        }
        r = evaluate(net)
        self.assertAlmostEqual(r["max_total"], 60, places=3)
        self.assertAlmostEqual(r["realistic_k"], 0.6, places=4)

    def test_flow_can_go_both_ways_through_link(self):
        # Шлюз 1 и шлюз 2 соединены; доступ 3 подключён только к шлюзу 2.
        # Канал шлюза 2 = 10, но через шлюз 1 (uplink 100) и линию 1—2 приходит ещё.
        net = {
            "nodes": [node(1, "gateway", uplink=100), node(2, "gateway", uplink=10),
                      node(3, "access")],
            "links": [{"id": 1, "a": 1, "b": 2, "capacity": 50},
                      {"id": 2, "a": 2, "b": 3, "capacity": 100}],
            "subs": [sub(101, 3, mx=100, mn=0)],
        }
        r = evaluate(net)
        self.assertAlmostEqual(r["max_total"], 60, places=3)


class ValidationTest(unittest.TestCase):
    def test_sub_on_core_node_rejected(self):
        net = chain()
        net["nodes"][1]["kind"] = "core"
        self.assertEqual(evaluate(net)["status"], "invalid")


class TopologyTest(unittest.TestCase):
    def test_generated_network_is_connected_and_degree_about_3(self):
        net = generate(n_gateways=3, n_core=8, n_access=12, seed=1)
        ids = [n["id"] for n in net["nodes"]]
        adj = {i: set() for i in ids}
        for l in net["links"]:
            adj[l["a"]].add(l["b"])
            adj[l["b"]].add(l["a"])
        seen, stack = set(), [ids[0]]
        while stack:
            v = stack.pop()
            if v not in seen:
                seen.add(v)
                stack.extend(adj[v] - seen)
        self.assertEqual(seen, set(ids))
        avg_deg = 2 * len(net["links"]) / len(ids)
        self.assertGreaterEqual(avg_deg, 2.5)
        self.assertLessEqual(avg_deg, 3.5)
        # у каждого узла доступа минимум две линии — один обрыв его не отрезает
        for n in net["nodes"]:
            if n["kind"] == "access":
                self.assertGreaterEqual(len(adj[n["id"]]), 2)


if __name__ == "__main__":
    unittest.main()
