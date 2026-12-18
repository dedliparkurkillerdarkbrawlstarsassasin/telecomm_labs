-- Задание 5. Хранение сети передачи данных (СПД) в БД telecomm.
-- Абоненты сети — это абоненты из таблицы cust, скорость доступа зависит от тарифа.

-- Скорость доступа по тарифу, Мбит/с: максимальная (запрос абонента)
-- и гарантированная по договору (минимум, который сеть обязана обеспечить).
CREATE TABLE IF NOT EXISTS net_tariff_speed (
    tariff      varchar(255) PRIMARY KEY REFERENCES tariffs(tariff) ON UPDATE CASCADE,
    max_mbps    numeric(10,2) NOT NULL CHECK (max_mbps > 0),
    min_mbps    numeric(10,2) NOT NULL CHECK (min_mbps >= 0),
    CHECK (min_mbps <= max_mbps)
);
INSERT INTO net_tariff_speed VALUES
    ('Mini',    20,  2),
    ('Middle',  50,  5),
    ('Maxi',   100, 10)
ON CONFLICT (tariff) DO NOTHING;

-- Узлы. kind: gateway — выход в Интернет (uplink_mbps — ёмкость внешнего канала),
-- core — транзитный узел, access — узел доступа (к нему подключаются абоненты).
-- capacity_mbps — производительность узла (сколько трафика он может пропустить).
CREATE TABLE IF NOT EXISTS net_node (
    node_id       serial PRIMARY KEY,
    name          text    NOT NULL UNIQUE,
    kind          text    NOT NULL CHECK (kind IN ('gateway', 'core', 'access')),
    capacity_mbps numeric(12,2) NOT NULL CHECK (capacity_mbps > 0),
    uplink_mbps   numeric(12,2) CHECK (uplink_mbps > 0),
    x             real NOT NULL DEFAULT 0,
    y             real NOT NULL DEFAULT 0,
    CHECK ((kind = 'gateway') = (uplink_mbps IS NOT NULL))
);

-- Линии связи (неориентированные): трафик может идти в любую сторону,
-- но суммарно не больше пропускной способности линии.
CREATE TABLE IF NOT EXISTS net_link (
    link_id       serial PRIMARY KEY,
    node_a        integer NOT NULL REFERENCES net_node(node_id) ON DELETE CASCADE,
    node_b        integer NOT NULL REFERENCES net_node(node_id) ON DELETE CASCADE,
    capacity_mbps numeric(12,2) NOT NULL CHECK (capacity_mbps > 0),
    CHECK (node_a < node_b),
    UNIQUE (node_a, node_b)
);

-- Подключение абонентов к узлам доступа. Скорость по умолчанию — из тарифа,
-- но для конкретного абонента её можно переопределить.
CREATE TABLE IF NOT EXISTS net_sub (
    cust_id       integer PRIMARY KEY REFERENCES cust(cust_id) ON DELETE CASCADE,
    node_id       integer NOT NULL REFERENCES net_node(node_id) ON DELETE CASCADE,
    max_mbps      numeric(10,2) CHECK (max_mbps > 0),
    min_mbps      numeric(10,2) CHECK (min_mbps >= 0)
);

-- Эффективные параметры абонента (переопределение или тариф).
CREATE OR REPLACE VIEW v_net_sub AS
SELECT s.cust_id, c.cname, c.tariff, s.node_id,
       COALESCE(s.max_mbps, ts.max_mbps) AS max_mbps,
       COALESCE(s.min_mbps, ts.min_mbps) AS min_mbps,
       (s.max_mbps IS NOT NULL OR s.min_mbps IS NOT NULL) AS overridden
  FROM net_sub s
  JOIN cust c USING (cust_id)
  JOIN net_tariff_speed ts USING (tariff);

-- История расчётов.
CREATE TABLE IF NOT EXISTS net_calc (
    calc_id     serial PRIMARY KEY,
    calc_at     timestamptz NOT NULL DEFAULT now(),
    n_nodes     integer NOT NULL,
    n_links     integer NOT NULL,
    n_subs      integer NOT NULL,
    status      text    NOT NULL,
    max_total   numeric(12,2),      -- максимальный суммарный поток
    optimistic  numeric(12,2),      -- min по абонентам из max индивидуальной скорости
    realistic_k numeric(8,4),       -- доля тарифной скорости, доступная всем сразу
    result      jsonb   NOT NULL
);
