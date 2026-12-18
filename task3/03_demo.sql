-- Задание 3. Демонстрация.

SELECT attr_id, attr_name, data_type, descr FROM cust_attr ORDER BY attr_id;

SELECT a.attr_name, count(*) AS filled
  FROM cust_attr_value v JOIN cust_attr a USING (attr_id)
 GROUP BY a.attr_name ORDER BY a.attr_name;

-- Crosstab-представление.
SELECT * FROM v_cust_attrs ORDER BY cust_id LIMIT 10;

-- Строк в представлении = абонентов, у которых есть хотя бы одно значение.
SELECT (SELECT count(*) FROM v_cust_attrs)                          AS view_rows,
       (SELECT count(DISTINCT cust_id) FROM cust_attr_value)        AS custs_with_attrs;

-- Пример использования: распределение пакетов интернета по тарифам.
SELECT tariff, data_gb, count(*) FROM v_cust_attrs
 WHERE data_gb IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2;

-- Изменение значения (upsert) и нормализация.
CALL set_attr_value(28282, 'data_gb', '0050');
CALL set_attr_value(28282, 'roaming', 'yes');
SELECT cust_id, data_gb, roaming FROM v_cust_attrs WHERE cust_id = 28282;

-- Новый атрибут добавляется без изменения структуры таблиц.
CALL add_attribute('loyalty_level', 'integer', 'Уровень программы лояльности');
CALL set_attr_value(28282, 'loyalty_level', '3');
SELECT * FROM v_cust_attr_long WHERE cust_id = 28282 ORDER BY attr_name;

-- Ошибки, которые ловят процедуры.
DO $$ BEGIN CALL set_attr_value(28282, 'data_gb', 'много');
EXCEPTION WHEN others THEN RAISE NOTICE 'Ожидаемая ошибка: %', SQLERRM; END $$;
DO $$ BEGIN CALL set_attr_value(28282, 'no_such_attr', '1');
EXCEPTION WHEN others THEN RAISE NOTICE 'Ожидаемая ошибка: %', SQLERRM; END $$;
DO $$ BEGIN CALL add_attribute('city', 'text');
EXCEPTION WHEN others THEN RAISE NOTICE 'Ожидаемая ошибка: %', SQLERRM; END $$;
DO $$ BEGIN CALL add_attribute('weight', 'float');
EXCEPTION WHEN others THEN RAISE NOTICE 'Ожидаемая ошибка: %', SQLERRM; END $$;
