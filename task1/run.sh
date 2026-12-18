#!/usr/bin/env bash
# Задание 1: замеры в отдельной БД telecomm_bench (основная БД telecomm не трогается).
set -e
D="$(cd "$(dirname "$0")" && pwd)"
P="$D/../pg.sh"
$P psql postgres -qc "DROP DATABASE IF EXISTS telecomm_bench" -c "CREATE DATABASE telecomm_bench TEMPLATE telecomm"
$P psql telecomm_bench -qc "TRUNCATE calls; TRUNCATE cust_call_totals"
$P psql telecomm_bench -q -f "$D/01_objects.sql"
$P psql telecomm_bench -f "$D/02_bench.sql" 2>&1 | tee "$D/results/bench.log"
$P psql telecomm_bench -c "\copy (SELECT * FROM v_bench) TO '$D/results/bench.csv' CSV HEADER"
echo "Готово: results/bench.log, results/bench.csv"
