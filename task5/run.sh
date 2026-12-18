#!/usr/bin/env bash
# Задание 5: запуск приложения. Нужен запущенный PostgreSQL проекта (../pg.sh start).
set -e
cd "$(dirname "$0")"
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
exec .venv/bin/python app.py
