# Практические задания 2026 — «Управление системами телекоммуникаций»

| Папка | Задание |
|---|---|
| `task1/` | Время генерации звонков и формирования итоговых показателей абонентов |
| `task2/` | Таблица платежей, процедура `balance_calc` |
| `task3/` | EAV-шаблон для абонентов, `crosstab` |
| `task4/` | Вариационные ряды (национальность, возраст, средняя длительность звонка) |
| `task5/` | Веб-приложение оценки пропускной способности СПД |
| `REPORT.md` | Отчёт по всем заданиям |
| `AI_DECLARATION.md` | Декларация о применении ИИ |

## База данных

Используется дамп курса `../telecomm_source_data_2026.sql` (в эту папку не копируется).
Работает на PostgreSQL 14+ (проверено на 14.15). Кластер хранится в `new/.pgdata`, порт 5440,
поэтому он не мешает другим установкам PostgreSQL.

Первый запуск (создать кластер и загрузить дамп):

```bash
cd new
initdb -D .pgdata -U postgres --auth=trust -E UTF8 --locale=C
./pg.sh start
psql -h localhost -p 5440 -U postgres -c "CREATE DATABASE telecomm"
./pg.sh psql telecomm -q -f ../telecomm_source_data_2026.sql
```

Дальше: `./pg.sh start` / `./pg.sh stop`, консоль — `./pg.sh psql telecomm`.

## Порядок выполнения

Задания 2 и 4 используют звонки, поэтому сначала нужно заполнить `calls`:

```bash
./pg.sh psql telecomm -f task1/01_objects.sql
./pg.sh psql telecomm -c "CALL generate_calls_arr(1000000)"
```

Затем каждое задание запускается своим `run.sh`:

```bash
task1/run.sh     # замеры, ~1,5 часа (в отдельной БД telecomm_bench); график: python3 task1/make_chart.py
task2/run.sh
task3/run.sh
task4/run.sh
task5/run.sh     # приложение: http://127.0.0.1:8090
```

Результаты (логи, CSV, график) сохраняются в `taskN/results/`.
