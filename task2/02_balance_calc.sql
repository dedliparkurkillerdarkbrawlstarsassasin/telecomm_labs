-- Задание 2. Процедура balance_calc — подсчёт баланса абонента.
--
-- Параметры:
--   p_cust_id — код абонента (обязательный, как в задании);
--   p_as_of   — «текущий момент», по умолчанию now(). Звонки в базе за 2022–2023 гг.,
--               поэтому для демонстрации удобно задавать дату явно.
--
-- Логика:
--   Период = 30 дней от cust.period_start.
--   Если период ещё не завершился (p_as_of < period_start + 30) — ничего не делаем.
--   Иначе:
--     1) берём текущий баланс;
--     2) считаем начисления за период: абонентская плата тарифа
--        + (исходящие минуты сверх лимита тарифа) * цена минуты;
--     3) прибавляем платежи за период;
--     4) новый баланс = баланс + платежи − начисления, задолженность = max(−баланс, 0);
--     5) сдвигаем period_start на 30 дней.
--   Если завершилось несколько периодов подряд (абонент давно не пересчитывался),
--   они закрываются по очереди в одном вызове.

CREATE OR REPLACE PROCEDURE balance_calc(
    IN p_cust_id integer,
    IN p_as_of   timestamp DEFAULT now()
)
LANGUAGE plpgsql AS $$
DECLARE
    c        record;
    p_start  date;
    p_end    date;
    bal      numeric(14,2);
    mins     integer;
    over_m   integer;
    over_c   numeric(12,2);
    paid     numeric(12,2);
    closed   integer := 0;
BEGIN
    SELECT cu.cust_id, cu.period_start, cu.balance,
           t.month_fee, t.minutes AS free_minutes, t.min_fee
      INTO c
      FROM cust cu JOIN tariffs t USING (tariff)
     WHERE cu.cust_id = p_cust_id
       FOR UPDATE OF cu;                      -- защита от параллельного пересчёта

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Абонент % не найден', p_cust_id;
    END IF;

    p_start := c.period_start;
    bal     := c.balance;

    WHILE p_start + 30 <= p_as_of::date LOOP
        p_end := p_start + 30;

        SELECT COALESCE(sum(duration), 0) INTO mins
          FROM calls
         WHERE cust_from = p_cust_id
           AND call_time >= p_start AND call_time < p_end;

        SELECT COALESCE(sum(amount), 0) INTO paid
          FROM payments
         WHERE cust_id = p_cust_id
           AND pay_time >= p_start AND pay_time < p_end;

        over_m := GREATEST(mins - c.free_minutes, 0);
        over_c := over_m * c.min_fee;

        INSERT INTO balance_history
              (cust_id, period_start, period_end, balance_before, month_fee,
               minutes_used, over_minutes, over_charge, paid, balance_after, debt)
        VALUES (p_cust_id, p_start, p_end, bal, c.month_fee,
                mins, over_m, over_c, paid,
                bal + paid - c.month_fee - over_c,
                GREATEST(-(bal + paid - c.month_fee - over_c), 0));

        bal     := bal + paid - c.month_fee - over_c;
        p_start := p_end;
        closed  := closed + 1;
    END LOOP;

    IF closed = 0 THEN
        RAISE NOTICE 'Абонент %: период с % ещё не завершён (до %), баланс не меняется',
            p_cust_id, c.period_start, c.period_start + 30;
        RETURN;
    END IF;

    UPDATE cust SET balance = bal, period_start = p_start WHERE cust_id = p_cust_id;
    RAISE NOTICE 'Абонент %: закрыто периодов %, баланс % → %, задолженность %',
        p_cust_id, closed, c.balance, bal, GREATEST(-bal, 0);
END;
$$;

-- Пересчёт всех абонентов (удобно для демонстрации).
CREATE OR REPLACE PROCEDURE balance_calc_all(IN p_as_of timestamp DEFAULT now())
LANGUAGE plpgsql AS $$
DECLARE r record;
BEGIN
    SET LOCAL client_min_messages = warning;   -- не печатать NOTICE на каждого абонента
    FOR r IN SELECT cust_id FROM cust ORDER BY cust_id LOOP
        CALL balance_calc(r.cust_id, p_as_of);
    END LOOP;
END;
$$;

-- Текущее состояние абонентов.
CREATE OR REPLACE VIEW v_cust_balance AS
SELECT c.cust_id, c.cname, c.tariff, c.period_start, c.balance,
       GREATEST(-c.balance, 0) AS debt
  FROM cust c;
