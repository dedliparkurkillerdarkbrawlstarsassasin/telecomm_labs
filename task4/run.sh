#!/usr/bin/env bash
# Задание 4 (основная БД telecomm; нужны звонки из задания 1).
set -e
D="$(cd "$(dirname "$0")" && pwd)"; P="$D/../pg.sh"
$P psql telecomm -q -f "$D/01_views.sql"
$P psql telecomm -f "$D/02_demo.sql" 2>&1 | tee "$D/results/demo.log"
