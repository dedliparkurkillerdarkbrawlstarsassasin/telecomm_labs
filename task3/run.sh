#!/usr/bin/env bash
# Задание 3 (основная БД telecomm).
set -e
D="$(cd "$(dirname "$0")" && pwd)"; P="$D/../pg.sh"
$P psql telecomm -q -f "$D/01_eav.sql"
$P psql telecomm -q -f "$D/02_fill_and_view.sql"
$P psql telecomm -f "$D/03_demo.sql" 2>&1 | tee "$D/results/demo.log"
