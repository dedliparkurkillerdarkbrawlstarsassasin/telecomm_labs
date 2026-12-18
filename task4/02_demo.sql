-- Задание 4. Демонстрация.

-- 1. Национальность: первые 15 строк ряда и общее число значений.
SELECT * FROM v_var_origin ORDER BY rank LIMIT 15;
SELECT count(*) AS distinct_origins, sum(n_i) AS total FROM v_var_origin;

-- 2. Возрастные категории.
SELECT * FROM v_var_age ORDER BY group_no;

-- 3. Средняя продолжительность звонка.
SELECT * FROM v_var_avg_duration ORDER BY midpoint;

-- Числовые характеристики ряда 3 по сгруппированным данным:
-- среднее, дисперсия и СКО через середины интервалов, мода — интервал с max частотой.
SELECT round(sum(midpoint * n_i) / sum(n_i), 3)                         AS mean,
       round(sum(n_i * (midpoint - s.m)^2) / sum(n_i), 3)               AS variance,
       round(sqrt(sum(n_i * (midpoint - s.m)^2) / sum(n_i)), 3)         AS std_dev,
       (SELECT interval_min FROM v_var_avg_duration ORDER BY n_i DESC LIMIT 1) AS modal_interval
  FROM v_var_avg_duration,
       (SELECT sum(midpoint * n_i) / sum(n_i) AS m FROM v_var_avg_duration) s
 GROUP BY s.m;

-- Проверка: суммы частот равны числу абонентов (для ряда 3 — абонентам со звонками).
SELECT (SELECT sum(n_i) FROM v_var_origin)                    AS origin_total,
       (SELECT sum(n_i) FROM v_var_age)                       AS age_total,
       (SELECT count(*) FROM cust)                            AS custs,
       (SELECT sum(n_i) FROM v_var_avg_duration)              AS dur_total,
       (SELECT count(DISTINCT cust_from) FROM calls)          AS custs_with_calls;
