-- Задание 3. Атрибуты, заполнение и crosstab-представление.

TRUNCATE cust_attr_value;
TRUNCATE cust_attr RESTART IDENTITY CASCADE;

CALL add_attribute('city',          'text',    'Город подключения');
CALL add_attribute('device',        'text',    'Тип устройства');
CALL add_attribute('data_gb',       'integer', 'Пакет мобильного интернета, ГБ');
CALL add_attribute('contract_date', 'date',    'Дата заключения договора');
CALL add_attribute('roaming',       'boolean', 'Подключён роуминг');

-- Заполнение через процедуру set_attr_value: каждый атрибут задаётся случайной
-- доле абонентов (50–90 %), поэтому у части абонентов часть атрибутов пустая —
-- типичная для EAV разреженность.
DO $$
DECLARE r record;
BEGIN
    FOR r IN SELECT cust_id FROM cust LOOP
        IF random() < 0.9 THEN
            CALL set_attr_value(r.cust_id, 'city',
                (ARRAY['Moscow','Saint Petersburg','Kazan','Novosibirsk','Yekaterinburg','Samara'])
                [1 + floor(random() * 6)::int]);
        END IF;
        IF random() < 0.7 THEN
            CALL set_attr_value(r.cust_id, 'device',
                (ARRAY['smartphone','feature phone','tablet','modem'])[1 + floor(random() * 4)::int]);
        END IF;
        IF random() < 0.6 THEN
            CALL set_attr_value(r.cust_id, 'data_gb',
                ((ARRAY[5, 10, 20, 50, 100])[1 + floor(random() * 5)::int])::text);
        END IF;
        IF random() < 0.8 THEN
            CALL set_attr_value(r.cust_id, 'contract_date',
                ('2015-01-01'::date + floor(random() * 2557)::int)::text);
        END IF;
        IF random() < 0.5 THEN
            CALL set_attr_value(r.cust_id, 'roaming', (random() < 0.3)::text);
        END IF;
    END LOOP;
END $$;

-- 4. Представление через CROSSTAB ------------------------------------------------
-- Первый запрос даёт строки (абонент, атрибут, значение), отсортированные по абоненту;
-- второй — фиксированный список столбцов. Форма crosstab с двумя аргументами
-- правильно раскладывает значения, даже если у абонента пропущена часть атрибутов.
-- Во внешнем SELECT значения приводятся к своим типам.
CREATE OR REPLACE VIEW v_cust_attrs AS
SELECT ct.cust_id,
       c.cname,
       c.tariff,
       ct.city,
       ct.device,
       ct.data_gb::integer        AS data_gb,
       ct.contract_date::date     AS contract_date,
       ct.roaming::boolean        AS roaming
  FROM crosstab(
         $q$ SELECT v.cust_id, a.attr_name, v.value
               FROM cust_attr_value v JOIN cust_attr a USING (attr_id)
              WHERE a.attr_name IN ('city','device','data_gb','contract_date','roaming')
              ORDER BY 1 $q$,
         $q$ VALUES ('city'), ('device'), ('data_gb'), ('contract_date'), ('roaming') $q$
       ) AS ct(cust_id integer, city text, device text, data_gb text,
               contract_date text, roaming text)
  JOIN cust c USING (cust_id);
