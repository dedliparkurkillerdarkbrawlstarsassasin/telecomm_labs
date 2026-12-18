-- Задание 2. Демонстрация.
-- Тестовые платежи: каждый 30-дневный период с 2022-01-01 абонент с вероятностью 85 %
-- вносит один платёж. Сумма — около абонентской платы (для Mini, где платы нет, — 50–400),
-- с разбросом ±40 %, поэтому у части абонентов возникает задолженность.
TRUNCATE payments RESTART IDENTITY;
TRUNCATE balance_history;
UPDATE cust SET period_start = '2022-01-01', balance = 0;

INSERT INTO payments (cust_id, pay_time, amount)
SELECT c.cust_id,
       '2022-01-01'::timestamp + (k * 30) * INTERVAL '1 day' + random() * INTERVAL '29 days',
       round(((CASE WHEN t.month_fee > 0 THEN t.month_fee ELSE 50 + random() * 350 END)
             * (0.6 + random() * 0.8))::numeric, -1)
  FROM cust c
  JOIN tariffs t USING (tariff)
 CROSS JOIN generate_series(0, 15) AS k
 WHERE random() < 0.85;

SELECT count(*) AS payments, sum(amount) AS total FROM payments;

-- 1. Период ещё не завершён — ничего не происходит.
CALL balance_calc(28282, '2022-01-20');
SELECT * FROM v_cust_balance WHERE cust_id = 28282;

-- 2. Первый период (2022-01-01 … 2022-01-31) завершён — баланс пересчитан.
CALL balance_calc(28282, '2022-02-05');
SELECT * FROM v_cust_balance WHERE cust_id = 28282;

-- 3. Повторный вызов в тот же день — второй период ещё идёт, изменений нет.
CALL balance_calc(28282, '2022-02-05');

-- 4. Давно не пересчитанный абонент — закрываются все завершённые периоды.
CALL balance_calc(28282, '2023-05-01');
SELECT period_start, period_end, balance_before, month_fee, minutes_used,
       over_minutes, over_charge, paid, balance_after, debt
  FROM balance_history WHERE cust_id = 28282 ORDER BY period_start;

-- 5. Несуществующий абонент — ошибка.
DO $$ BEGIN
    CALL balance_calc(-1, '2023-05-01');
EXCEPTION WHEN others THEN RAISE NOTICE 'Ожидаемая ошибка: %', SQLERRM;
END $$;

-- 6. Пересчёт всех абонентов на 2023-05-01 и итоги по тарифам.
\timing on
CALL balance_calc_all('2023-05-01');
\timing off
SELECT tariff,
       count(*)                                AS custs,
       count(*) FILTER (WHERE balance < 0)     AS debtors,
       round(avg(balance), 2)                  AS avg_balance,
       sum(debt)                               AS total_debt
  FROM v_cust_balance GROUP BY tariff ORDER BY tariff;

-- Проверка: баланс в cust совпадает с последней записью истории.
SELECT count(*) AS mismatches
  FROM cust c
  JOIN LATERAL (SELECT balance_after FROM balance_history h
                 WHERE h.cust_id = c.cust_id ORDER BY period_start DESC LIMIT 1) h ON true
 WHERE h.balance_after <> c.balance;

-- Топ-5 должников.
SELECT * FROM v_cust_balance ORDER BY balance LIMIT 5;
