-- Задание 1. Полный набор замеров (выполняется в отдельной БД telecomm_bench).
-- Быстрые процедуры — по 3 повтора, медленные исходные — по одному
-- (generate_calls / generate_calls_2 на 1 млн звонков идут ~22 минуты каждая).
TRUNCATE bench_runs;
\timing on
CALL bench('generate_calls_arr',   50000, 1);
CALL bench('generate_calls_arr',   50000, 2);
CALL bench('generate_calls_arr',   50000, 3);
CALL bench('generate_calls_arr',  100000, 1);
CALL bench('generate_calls_arr',  100000, 2);
CALL bench('generate_calls_arr',  100000, 3);
CALL bench('generate_calls_arr',  200000, 1);
CALL bench('generate_calls_arr',  200000, 2);
CALL bench('generate_calls_arr',  200000, 3);
CALL bench('generate_calls_arr',  500000, 1);
CALL bench('generate_calls_arr',  500000, 2);
CALL bench('generate_calls_arr',  500000, 3);
CALL bench('generate_calls_arr', 1000000, 1);
CALL bench('generate_calls_arr', 1000000, 2);
CALL bench('generate_calls_arr', 1000000, 3);
CALL bench('generate_calls_3',     50000);
CALL bench('generate_calls_3',    100000);
CALL bench('generate_calls_3',    200000);
CALL bench('generate_calls_3',    500000);
CALL bench('generate_calls_3',   1000000);
CALL bench('generate_calls',       50000);
CALL bench('generate_calls_2',     50000);
CALL bench('generate_calls',      100000);
CALL bench('generate_calls_2',    100000);
CALL bench('generate_calls',      200000);
CALL bench('generate_calls_2',    200000);
CALL bench('generate_calls',      500000);
CALL bench('generate_calls_2',    500000);
CALL bench('generate_calls',     1000000);
CALL bench('generate_calls_2',   1000000);
SELECT * FROM v_bench;
