-- Задание 1. Объекты для замеров.
-- Исходные процедуры generate_calls, generate_calls_2, generate_calls_3 и функция
-- random_cust() взяты из дампа без изменений. Здесь добавляются:
--   * generate_calls_arr(n) — своя быстрая генерация через массив id абонентов;
--   * cust_call_totals + build_cust_totals() — итоговые показатели абонентов;
--   * bench_runs + bench(proc, n, rep) — журнал замеров.

-- Своя процедура генерации -----------------------------------------------------
-- Идея: id всех абонентов один раз читаются в массив, дальше случайный абонент —
-- это ids[1 + floor(random()*n)], обращение к элементу массива O(1).
-- Звонки вставляются одним INSERT ... SELECT по generate_series, без цикла.
CREATE OR REPLACE PROCEDURE generate_calls_arr(IN number_calls integer)
LANGUAGE plpgsql AS $$
DECLARE
    ids integer[];
    n   integer;
BEGIN
    SELECT array_agg(cust_id) INTO ids FROM cust;
    n := cardinality(ids);
    INSERT INTO calls (tmp_number, cust_from, cust_to, call_time, duration)
    SELECT g,
           ids[1 + floor(random() * n)::int],
           ids[1 + floor(random() * n)::int],
           '2022-01-01'::timestamp + INTERVAL '1 sec' * (random() * 41817600),
           random() * 25 + 1
      FROM generate_series(1, number_calls) AS g;
END;
$$;

-- Итоговые показатели абонентов --------------------------------------------------
-- Период звонков в дампе: 41 817 600 с от 2022-01-01 = 484 дня = 16 расчётных месяцев.
-- Стоимость: абонентская плата за каждый месяц + сверхлимитные минуты исходящих звонков
-- по тарифу, лимит считается помесячно.
CREATE TABLE IF NOT EXISTS cust_call_totals (
    cust_id        integer PRIMARY KEY REFERENCES cust(cust_id),
    tariff         varchar(255),
    calls_out      integer NOT NULL,
    calls_in       integer NOT NULL,
    minutes_out    integer NOT NULL,
    minutes_in     integer NOT NULL,
    avg_out        numeric(6,2),
    over_minutes   integer NOT NULL,
    total_charge   numeric(14,2) NOT NULL
);

CREATE OR REPLACE PROCEDURE build_cust_totals()
LANGUAGE plpgsql AS $$
DECLARE
    n_months integer := 16;
BEGIN
    TRUNCATE cust_call_totals;
    INSERT INTO cust_call_totals
    WITH monthly AS (            -- исходящие минуты абонента по месяцам
        SELECT cust_from AS cust_id,
               date_trunc('month', call_time) AS m,
               count(*)       AS cnt,
               sum(duration)  AS mins
          FROM calls
         GROUP BY 1, 2),
    out_tot AS (
        SELECT mo.cust_id,
               sum(mo.cnt)  AS calls_out,
               sum(mo.mins) AS minutes_out,
               sum(GREATEST(mo.mins - t.minutes, 0)) AS over_minutes
          FROM monthly mo
          JOIN cust c    ON c.cust_id = mo.cust_id
          JOIN tariffs t ON t.tariff  = c.tariff
         GROUP BY mo.cust_id),
    in_tot AS (
        SELECT cust_to AS cust_id, count(*) AS calls_in, sum(duration) AS minutes_in
          FROM calls GROUP BY cust_to)
    SELECT c.cust_id, c.tariff,
           COALESCE(o.calls_out, 0), COALESCE(i.calls_in, 0),
           COALESCE(o.minutes_out, 0), COALESCE(i.minutes_in, 0),
           round(o.minutes_out::numeric / NULLIF(o.calls_out, 0), 2),
           COALESCE(o.over_minutes, 0),
           t.month_fee * n_months + COALESCE(o.over_minutes, 0) * t.min_fee
      FROM cust c
      JOIN tariffs t USING (tariff)
      LEFT JOIN out_tot o USING (cust_id)
      LEFT JOIN in_tot  i USING (cust_id);
END;
$$;

-- Журнал замеров -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bench_runs (
    run_id     serial PRIMARY KEY,
    proc_name  text    NOT NULL,
    n_calls    integer NOT NULL,
    rep        integer NOT NULL,
    gen_ms     numeric(12,1) NOT NULL,   -- генерация звонков
    totals_ms  numeric(12,1) NOT NULL,   -- формирование итоговых показателей
    rows_ok    boolean NOT NULL,         -- в calls ровно n_calls строк
    run_at     timestamptz NOT NULL DEFAULT now()
);

-- Один замер: очистить calls, сгенерировать n звонков процедурой proc,
-- построить итоги абонентов, записать оба времени.
CREATE OR REPLACE PROCEDURE bench(IN proc text, IN n integer, IN rep integer DEFAULT 1)
LANGUAGE plpgsql AS $$
DECLARE
    t0 timestamptz; t1 timestamptz; t2 timestamptz;
    cnt bigint;
BEGIN
    TRUNCATE calls;
    COMMIT;
    t0 := clock_timestamp();
    EXECUTE format('CALL %I(%s)', proc, n);
    COMMIT;
    t1 := clock_timestamp();
    CALL build_cust_totals();
    COMMIT;
    t2 := clock_timestamp();
    SELECT count(*) INTO cnt FROM calls;
    INSERT INTO bench_runs (proc_name, n_calls, rep, gen_ms, totals_ms, rows_ok)
    VALUES (proc, n, rep,
            extract(epoch FROM t1 - t0) * 1000,
            extract(epoch FROM t2 - t1) * 1000,
            cnt = n);
    COMMIT;
    RAISE NOTICE '% n=% rep=%: gen % ms, totals % ms',
        proc, n, rep, round(extract(epoch FROM t1 - t0) * 1000),
        round(extract(epoch FROM t2 - t1) * 1000);
END;
$$;

-- Сводка: среднее по повторам, время на один звонок, скорость.
CREATE OR REPLACE VIEW v_bench AS
SELECT proc_name, n_calls,
       count(*)                                   AS reps,
       round(avg(gen_ms))                         AS gen_ms,
       round(avg(gen_ms) * 1000 / n_calls, 1)     AS us_per_call,
       round(n_calls / (avg(gen_ms) / 1000))      AS calls_per_sec,
       round(avg(totals_ms))                      AS totals_ms,
       bool_and(rows_ok)                          AS rows_ok
  FROM bench_runs
 GROUP BY proc_name, n_calls
 ORDER BY proc_name, n_calls;
