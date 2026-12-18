-- Задание 4. Вариационные ряды по абонентам.
-- В каждом ряду:  n_i — частота, w_i — относительная частота (%),
--                 cum_n — накопленная частота, cum_w — накопленная относительная частота (%).

-- 1. По национальности (origin) — дискретный (атрибутивный) ряд --------------------
-- Значения упорядочены по убыванию частоты; NULL/пустое origin выводится как 'Unknown'.
CREATE OR REPLACE VIEW v_var_origin AS
WITH f AS (
    SELECT COALESCE(NULLIF(trim(origin), ''), 'Unknown') AS origin, count(*) AS n_i
      FROM cust GROUP BY 1)
SELECT row_number() OVER (ORDER BY n_i DESC, origin)               AS rank,
       origin,
       n_i,
       round(100.0 * n_i / sum(n_i) OVER (), 2)                     AS w_i,
       sum(n_i) OVER (ORDER BY n_i DESC, origin)                    AS cum_n,
       round(100.0 * sum(n_i) OVER (ORDER BY n_i DESC, origin)
                   / sum(n_i) OVER (), 2)                           AS cum_w
  FROM f;

-- 2. По возрастным категориям — интервальный ряд -----------------------------------
-- Границы категорий вынесены в таблицу, чтобы их можно было поменять под пример
-- с занятия без переписывания представления. Интервал [age_from, age_to).
CREATE TABLE IF NOT EXISTS age_groups (
    group_no  integer PRIMARY KEY,
    label     text    NOT NULL,
    age_from  integer NOT NULL,
    age_to    integer NOT NULL CHECK (age_to > age_from)
);
INSERT INTO age_groups VALUES
    (1, 'до 25',   0,  25),
    (2, '25–34',  25,  35),
    (3, '35–44',  35,  45),
    (4, '45–54',  45,  55),
    (5, '55–64',  55,  65),
    (6, '65 и старше', 65, 200)
ON CONFLICT (group_no) DO NOTHING;

-- Возраст считается на текущую дату из готового представления cust_age (есть в дампе).
CREATE OR REPLACE VIEW v_var_age AS
WITH f AS (
    SELECT g.group_no, g.label, g.age_from, g.age_to, count(a.cust_id) AS n_i
      FROM age_groups g
      LEFT JOIN cust_age a ON a.c_age >= g.age_from AND a.c_age < g.age_to
     GROUP BY g.group_no, g.label, g.age_from, g.age_to)
SELECT group_no,
       label                                                     AS age_group,
       n_i,
       round(100.0 * n_i / sum(n_i) OVER (), 2)                  AS w_i,
       sum(n_i) OVER (ORDER BY group_no)                         AS cum_n,
       round(100.0 * sum(n_i) OVER (ORDER BY group_no)
                   / sum(n_i) OVER (), 2)                        AS cum_w
  FROM f;

-- 3. По средней продолжительности звонка — интервальный ряд ----------------------
-- Для каждого абонента — средняя длительность его исходящих звонков.
-- Абоненты без исходящих звонков в ряд не входят (у них средняя не определена).
-- Интервалы шириной 1 минута: [k, k+1).
CREATE OR REPLACE VIEW v_var_avg_duration AS
WITH per_cust AS (
    SELECT cust_from AS cust_id, avg(duration) AS avg_dur
      FROM calls WHERE cust_from IS NOT NULL
     GROUP BY cust_from),
f AS (
    SELECT floor(avg_dur)::int AS lo, count(*) AS n_i
      FROM per_cust GROUP BY 1)
SELECT format('[%s; %s)', lo, lo + 1)                           AS interval_min,
       lo + 0.5                                                  AS midpoint,
       n_i,
       round(100.0 * n_i / sum(n_i) OVER (), 2)                  AS w_i,
       sum(n_i) OVER (ORDER BY lo)                               AS cum_n,
       round(100.0 * sum(n_i) OVER (ORDER BY lo)
                   / sum(n_i) OVER (), 2)                        AS cum_w
  FROM f;
