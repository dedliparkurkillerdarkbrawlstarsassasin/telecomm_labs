-- Задание 2. Платежи и баланс абонента.

-- Абоненты: дата начала текущего расчётного периода и баланс на эту дату.
-- Положительный баланс — переплата, отрицательный — задолженность.
ALTER TABLE cust ADD COLUMN IF NOT EXISTS period_start date          NOT NULL DEFAULT '2022-01-01';
ALTER TABLE cust ADD COLUMN IF NOT EXISTS balance      numeric(14,2) NOT NULL DEFAULT 0;

-- Платежи.
CREATE TABLE IF NOT EXISTS payments (
    id_payment serial PRIMARY KEY,
    cust_id    integer       NOT NULL REFERENCES cust(cust_id) ON UPDATE CASCADE ON DELETE CASCADE,
    pay_time   timestamp     NOT NULL,
    amount     numeric(12,2) NOT NULL CHECK (amount > 0)
);
CREATE INDEX IF NOT EXISTS payments_cust_time_idx ON payments (cust_id, pay_time);

-- Для выборки исходящих звонков абонента за период.
CREATE INDEX IF NOT EXISTS calls_from_time_idx ON calls (cust_from, call_time);

-- История закрытых периодов: чтобы было видно, из чего сложился баланс.
CREATE TABLE IF NOT EXISTS balance_history (
    cust_id        integer       NOT NULL REFERENCES cust(cust_id) ON DELETE CASCADE,
    period_start   date          NOT NULL,
    period_end     date          NOT NULL,          -- не включается
    balance_before numeric(14,2) NOT NULL,
    month_fee      numeric(12,2) NOT NULL,
    minutes_used   integer       NOT NULL,
    over_minutes   integer       NOT NULL,
    over_charge    numeric(12,2) NOT NULL,
    paid           numeric(12,2) NOT NULL,
    balance_after  numeric(14,2) NOT NULL,
    debt           numeric(14,2) NOT NULL,          -- задолженность = max(-balance_after, 0)
    calculated_at  timestamptz   NOT NULL DEFAULT now(),
    PRIMARY KEY (cust_id, period_start)
);
