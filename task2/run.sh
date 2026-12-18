#!/usr/bin/env bash
# Задание 2 (в основной БД telecomm; нужны звонки из задания 1).
set -e
D="$(cd "$(dirname "$0")" && pwd)"; P="$D/../pg.sh"
$P psql telecomm -q -f "$D/01_schema.sql"
$P psql telecomm -q -f "$D/02_balance_calc.sql"
$P psql telecomm -f "$D/03_demo.sql" 2>&1 | tee "$D/results/demo.log"
