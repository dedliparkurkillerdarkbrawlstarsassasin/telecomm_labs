-- Задание 3. EAV (Entity – Attribute – Value) для абонентов.
--
-- Entity    — абонент (существующая таблица cust);
-- Attribute — справочник атрибутов cust_attr (имя, тип, описание);
-- Value     — cust_attr_value: значение атрибута для абонента.
--
-- Значение хранится в текстовом поле, но при записи проверяется приведением к типу
-- атрибута, поэтому в базе не может оказаться, например, «abc» в числовом атрибуте.

CREATE EXTENSION IF NOT EXISTS tablefunc;   -- crosstab()

CREATE TABLE IF NOT EXISTS cust_attr (
    attr_id    serial PRIMARY KEY,
    attr_name  text NOT NULL UNIQUE CHECK (attr_name ~ '^[a-z][a-z0-9_]*$'),
    data_type  text NOT NULL CHECK (data_type IN ('text', 'integer', 'numeric', 'date', 'boolean')),
    descr      text
);

CREATE TABLE IF NOT EXISTS cust_attr_value (
    cust_id    integer NOT NULL REFERENCES cust(cust_id)        ON DELETE CASCADE,
    attr_id    integer NOT NULL REFERENCES cust_attr(attr_id)   ON DELETE CASCADE,
    value      text    NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cust_id, attr_id)
);
CREATE INDEX IF NOT EXISTS cust_attr_value_attr_idx ON cust_attr_value (attr_id);

-- 2. Добавление атрибута -----------------------------------------------------------
CREATE OR REPLACE PROCEDURE add_attribute(
    IN p_name  text,
    IN p_type  text DEFAULT 'text',
    IN p_descr text DEFAULT NULL
)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO cust_attr (attr_name, data_type, descr)
    VALUES (lower(p_name), lower(p_type), p_descr);
EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION 'Атрибут "%" уже существует', p_name;
    WHEN check_violation THEN
        RAISE EXCEPTION 'Недопустимое имя "%" или тип "%" (типы: text, integer, numeric, date, boolean)',
            p_name, p_type;
END;
$$;

-- 3. Добавление (или изменение) значения ---------------------------------------
CREATE OR REPLACE PROCEDURE set_attr_value(
    IN p_cust_id integer,
    IN p_attr    text,
    IN p_value   text
)
LANGUAGE plpgsql AS $$
DECLARE
    a cust_attr%ROWTYPE;
    v text;
BEGIN
    SELECT * INTO a FROM cust_attr WHERE attr_name = lower(p_attr);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Атрибут "%" не найден', p_attr;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM cust WHERE cust_id = p_cust_id) THEN
        RAISE EXCEPTION 'Абонент % не найден', p_cust_id;
    END IF;

    -- Проверка типа: значение приводится к типу атрибута и сохраняется
    -- в нормализованном виде (например, '007' → '7', 'yes' → 'true').
    BEGIN
        EXECUTE format('SELECT ($1)::%s::text', a.data_type) INTO v USING p_value;
    EXCEPTION WHEN others THEN
        RAISE EXCEPTION 'Значение "%" не подходит для атрибута "%" типа %',
            p_value, a.attr_name, a.data_type;
    END;

    INSERT INTO cust_attr_value (cust_id, attr_id, value)
    VALUES (p_cust_id, a.attr_id, v)
    ON CONFLICT (cust_id, attr_id)
    DO UPDATE SET value = EXCLUDED.value, updated_at = now();
END;
$$;

-- Удобное «длинное» представление: абонент — атрибут — значение.
CREATE OR REPLACE VIEW v_cust_attr_long AS
SELECT v.cust_id, c.cname, a.attr_name, a.data_type, v.value
  FROM cust_attr_value v
  JOIN cust_attr a USING (attr_id)
  JOIN cust c      USING (cust_id);
