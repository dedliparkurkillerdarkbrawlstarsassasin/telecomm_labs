"""Веб-приложение «Пропускная способность СПД».

Сервер — стандартная библиотека Python (http.server), данные — PostgreSQL (БД telecomm),
расчёт — netcalc.model (линейное программирование, SciPy/HiGHS), интерфейс — static/index.html.

Запуск:  .venv/bin/python app.py      →  http://127.0.0.1:8090
Подключение к БД: переменная NETCALC_DSN
(по умолчанию postgresql://postgres@localhost:5440/telecomm).
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import psycopg
from psycopg.rows import dict_row

from netcalc.model import evaluate
from netcalc.topology import generate

BASE = Path(__file__).parent
DSN = os.environ.get("NETCALC_DSN", "postgresql://postgres@localhost:5440/telecomm")
HOST, PORT = "127.0.0.1", int(os.environ.get("NETCALC_PORT", "8090"))


class ApiError(Exception):
    def __init__(self, msg, status=HTTPStatus.BAD_REQUEST):
        super().__init__(msg)
        self.status = status


def db():
    return psycopg.connect(DSN, row_factory=dict_row)


def _num(v):
    return float(v) if isinstance(v, Decimal) else v


def _clean(rows):
    return [{k: _num(v) for k, v in r.items()} for r in rows]


# ------------------------------------------------------------------ чтение сети

def load_network(cur) -> dict:
    cur.execute("SELECT node_id AS id, name, kind, capacity_mbps AS capacity, "
                "uplink_mbps AS uplink, x, y FROM net_node ORDER BY node_id")
    nodes = _clean(cur.fetchall())
    cur.execute("SELECT link_id AS id, node_a AS a, node_b AS b, capacity_mbps AS capacity "
                "FROM net_link ORDER BY link_id")
    links = _clean(cur.fetchall())
    cur.execute("SELECT cust_id, cname AS name, tariff, node_id, max_mbps AS max, "
                "min_mbps AS min, overridden FROM v_net_sub ORDER BY node_id, cust_id")
    subs = _clean(cur.fetchall())
    return {"nodes": nodes, "links": links, "subs": subs}


def network_payload(cur) -> dict:
    net = load_network(cur)
    cur.execute("SELECT tariff, max_mbps AS max, min_mbps AS min FROM net_tariff_speed ORDER BY max_mbps")
    net["speeds"] = _clean(cur.fetchall())
    return net


# ------------------------------------------------------------------ изменение сети

def replace_network(cur, nodes, links, subs):
    """Полная замена сети. id в nodes/links — локальные, в БД выдаются новые."""
    cur.execute("TRUNCATE net_sub, net_link, net_node RESTART IDENTITY CASCADE")
    id_map = {}
    for n in nodes:
        cur.execute(
            "INSERT INTO net_node (name, kind, capacity_mbps, uplink_mbps, x, y) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING node_id",
            (n["name"], n["kind"], n["capacity"],
             n.get("uplink") if n["kind"] == "gateway" else None,
             n.get("x", 0), n.get("y", 0)))
        id_map[n["id"]] = cur.fetchone()["node_id"]
    for l in links:
        a, b = sorted((id_map[l["a"]], id_map[l["b"]]))
        cur.execute("INSERT INTO net_link (node_a, node_b, capacity_mbps) VALUES (%s, %s, %s)",
                    (a, b, l["capacity"]))
    for s in subs:
        cur.execute("INSERT INTO net_sub (cust_id, node_id, max_mbps, min_mbps) VALUES (%s, %s, %s, %s)",
                    (s["cust_id"], id_map[s["node_id"]], s.get("max_override"), s.get("min_override")))


def api_generate(cur, body):
    n_g = int(body.get("gateways", 3))
    n_c = int(body.get("core", 8))
    n_a = int(body.get("access", 12))
    n_s = int(body.get("subscribers", 60))
    if not (1 <= n_g <= 10 and 2 <= n_c <= 40 and 1 <= n_a <= 60 and 1 <= n_s <= 500):
        raise ApiError("Допустимо: шлюзов 1–10, транзитных 2–40, доступа 1–60, абонентов 1–500")
    seed = body.get("seed")
    net = generate(n_g, n_c, n_a, seed=seed)
    rng = random.Random(seed)
    # случайные абоненты из таблицы cust
    cur.execute("SELECT cust_id FROM cust ORDER BY random() LIMIT %s", (n_s,))
    custs = [r["cust_id"] for r in cur.fetchall()]
    access = [n["id"] for n in net["nodes"] if n["kind"] == "access"]
    subs = [{"cust_id": c, "node_id": rng.choice(access)} for c in custs]
    replace_network(cur, net["nodes"], net["links"], subs)


def api_import(cur, body):
    try:
        nodes, links = body["nodes"], body["links"]
        subs = body.get("subs", [])
        ids = {n["id"] for n in nodes}
        for l in links:
            if l["a"] not in ids or l["b"] not in ids:
                raise ApiError(f"Линия {l} ссылается на неизвестный узел")
        for s in subs:
            if s["node_id"] not in ids:
                raise ApiError(f"Абонент {s['cust_id']} подключён к неизвестному узлу")
            # при импорте сохраняются переопределения скоростей, если они были
            if s.get("overridden"):
                s["max_override"], s["min_override"] = s.get("max"), s.get("min")
    except (KeyError, TypeError) as e:
        raise ApiError(f"Неверный формат файла: нет поля {e}")
    replace_network(cur, nodes, links, subs)


NODE_FIELDS = {"name": "name", "kind": "kind", "capacity": "capacity_mbps",
               "uplink": "uplink_mbps", "x": "x", "y": "y"}
LINK_FIELDS = {"capacity": "capacity_mbps"}
SUB_FIELDS = {"node_id": "node_id", "max": "max_mbps", "min": "min_mbps"}


def _update(cur, table, key, obj_id, body, fields):
    sets, vals = [], []
    for k, col in fields.items():
        if k in body:
            v = body[k]
            sets.append(f"{col} = %s")
            vals.append(None if v == "" else v)
    if not sets:
        raise ApiError("Нечего менять")
    cur.execute(f"UPDATE {table} SET {', '.join(sets)} WHERE {key} = %s", (*vals, obj_id))
    if cur.rowcount == 0:
        raise ApiError("Объект не найден", HTTPStatus.NOT_FOUND)


def api_add_node(cur, body):
    kind = body.get("kind", "core")
    cur.execute("SELECT count(*) AS n FROM net_node WHERE kind = %s", (kind,))
    prefix = {"gateway": "G", "core": "C", "access": "A"}.get(kind, "N")
    name = body.get("name") or f"{prefix}{cur.fetchone()['n'] + 1}"
    cur.execute("SELECT 1 FROM net_node WHERE name = %s", (name,))
    if cur.fetchone():
        name = f"{name}_{random.randint(100, 999)}"
    default_cap = {"gateway": 3000, "core": 2000, "access": 500}.get(kind, 500)
    cur.execute(
        "INSERT INTO net_node (name, kind, capacity_mbps, uplink_mbps, x, y) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (name, kind, body.get("capacity", default_cap),
         body.get("uplink", 1000) if kind == "gateway" else None,
         body.get("x", 500), body.get("y", 250)))


def api_add_link(cur, body):
    a, b = int(body["a"]), int(body["b"])
    if a == b:
        raise ApiError("Линия не может соединять узел сам с собой")
    a, b = sorted((a, b))
    cur.execute("INSERT INTO net_link (node_a, node_b, capacity_mbps) VALUES (%s, %s, %s)",
                (a, b, body.get("capacity", 300)))


def api_add_sub(cur, body):
    node_id = int(body["node_id"])
    cust_id = body.get("cust_id")
    if not cust_id:
        cur.execute("SELECT cust_id FROM cust WHERE cust_id NOT IN (SELECT cust_id FROM net_sub) "
                    "ORDER BY random() LIMIT 1")
        cust_id = cur.fetchone()["cust_id"]
    cur.execute("INSERT INTO net_sub (cust_id, node_id) VALUES (%s, %s)", (int(cust_id), node_id))


def api_calculate(cur, body):
    net = load_network(cur)
    use_min = bool(body.get("use_min", True))
    res = evaluate(net, use_min=use_min)
    cur.execute(
        "INSERT INTO net_calc (n_nodes, n_links, n_subs, status, max_total, optimistic, realistic_k, result) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING calc_id, calc_at",
        (len(net["nodes"]), len(net["links"]), len(net["subs"]), res["status"],
         res.get("max_total"), res.get("optimistic"), res.get("realistic_k"),
         json.dumps(res, default=str)))
    row = cur.fetchone()
    res["calc_id"] = row["calc_id"]
    res["calc_at"] = row["calc_at"].isoformat()
    return res


def api_history(cur):
    cur.execute("SELECT calc_id, calc_at, n_nodes, n_links, n_subs, status, max_total, "
                "optimistic, realistic_k, result->'use_min' AS use_min "
                "FROM net_calc ORDER BY calc_id DESC LIMIT 15")
    rows = _clean(cur.fetchall())
    for r in rows:
        r["calc_at"] = r["calc_at"].isoformat()
    return rows


def api_cust_search(cur, q):
    cur.execute("SELECT cust_id, cname, tariff FROM cust "
                "WHERE (cust_id::text = %s OR cname ILIKE %s) "
                "AND cust_id NOT IN (SELECT cust_id FROM net_sub) ORDER BY cname LIMIT 10",
                (q, q + "%"))
    return cur.fetchall()


# ------------------------------------------------------------------ HTTP

ROUTES = [
    ("GET",    r"/api/network",             lambda c, b, m: network_payload(c)),
    ("GET",    r"/api/history",             lambda c, b, m: api_history(c)),
    ("GET",    r"/api/cust\?q=(.*)",        lambda c, b, m: api_cust_search(c, m[0])),
    ("POST",   r"/api/generate",            lambda c, b, m: api_generate(c, b)),
    ("POST",   r"/api/import",              lambda c, b, m: api_import(c, b)),
    ("POST",   r"/api/calculate",           lambda c, b, m: api_calculate(c, b)),
    ("POST",   r"/api/node",                lambda c, b, m: api_add_node(c, b)),
    ("PUT",    r"/api/node/(\d+)",          lambda c, b, m: _update(c, "net_node", "node_id", int(m[0]), b, NODE_FIELDS)),
    ("DELETE", r"/api/node/(\d+)",          lambda c, b, m: c.execute("DELETE FROM net_node WHERE node_id = %s", (int(m[0]),))),
    ("POST",   r"/api/link",                lambda c, b, m: api_add_link(c, b)),
    ("PUT",    r"/api/link/(\d+)",          lambda c, b, m: _update(c, "net_link", "link_id", int(m[0]), b, LINK_FIELDS)),
    ("DELETE", r"/api/link/(\d+)",          lambda c, b, m: c.execute("DELETE FROM net_link WHERE link_id = %s", (int(m[0]),))),
    ("POST",   r"/api/sub",                 lambda c, b, m: api_add_sub(c, b)),
    ("PUT",    r"/api/sub/(\d+)",           lambda c, b, m: _update(c, "net_sub", "cust_id", int(m[0]), b, SUB_FIELDS)),
    ("DELETE", r"/api/sub/(\d+)",           lambda c, b, m: c.execute("DELETE FROM net_sub WHERE cust_id = %s", (int(m[0]),))),
    ("PUT",    r"/api/speed/(\w+)",         lambda c, b, m: _update(c, "net_tariff_speed", "tariff", m[0], b,
                                                                     {"max": "max_mbps", "min": "min_mbps"})),
]


CHECK_MSG = {
    "net_node_capacity_mbps_check": "Производительность узла должна быть больше 0",
    "net_node_uplink_mbps_check": "Канал в Интернет должен быть больше 0",
    "net_node_check": "Канал в Интернет задаётся только у шлюза (и у шлюза обязателен)",
    "net_link_capacity_mbps_check": "Пропускная способность линии должна быть больше 0",
    "net_sub_max_mbps_check": "Максимальная скорость абонента должна быть больше 0",
    "net_sub_min_mbps_check": "Гарантированная скорость не может быть отрицательной",
    "net_tariff_speed_check": "Гарантированная скорость тарифа не может быть больше максимальной",
    "net_tariff_speed_max_mbps_check": "Максимальная скорость тарифа должна быть больше 0",
    "net_tariff_speed_min_mbps_check": "Гарантированная скорость тарифа не может быть отрицательной",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path))

    def _send(self, status, payload, ctype="application/json; charset=utf-8"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle(self):
        if self.command == "GET" and self.path in ("/", "/index.html"):
            return self._send(200, (BASE / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
        for method, pattern, fn in ROUTES:
            m = re.fullmatch(pattern, self.path)
            if method == self.command and m:
                break
        else:
            return self._send(404, {"error": "Не найдено"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
            groups = [unquote(g) for g in m.groups()]
            with db() as conn, conn.cursor() as cur:
                result = fn(cur, body, groups)
                if self.command != "GET" and not self.path.startswith("/api/calculate"):
                    result = network_payload(cur)        # клиенту сразу актуальная сеть
            self._send(200, result if result is not None else {"ok": True})
        except ApiError as e:
            self._send(e.status, {"error": str(e)})
        except psycopg.errors.UniqueViolation:
            self._send(400, {"error": "Такой объект уже есть (дубликат имени, линии или абонента)"})
        except psycopg.errors.ForeignKeyViolation:
            self._send(400, {"error": "Ссылка на несуществующий объект (узел или абонент)"})
        except psycopg.errors.CheckViolation as e:
            self._send(400, {"error": CHECK_MSG.get(e.diag.constraint_name,
                                                    f"Недопустимое значение ({e.diag.constraint_name})")})
        except (ValueError, KeyError, json.JSONDecodeError) as e:
            self._send(400, {"error": f"Неверные данные: {e}"})
        except psycopg.Error as e:
            self._send(500, {"error": f"Ошибка БД: {e.diag.message_primary or e}"})

    do_GET = do_POST = do_PUT = do_DELETE = _handle


def main():
    with db() as conn:
        conn.execute((BASE / "schema.sql").read_text())
    print(f"Сервер: http://{HOST}:{PORT}   БД: {DSN}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
