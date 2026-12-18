#!/usr/bin/env bash
# Управление локальным PostgreSQL проекта (кластер в new/.pgdata, порт 5440).
#   ./pg.sh start | stop | psql [db] [args...]
cd "$(dirname "$0")"
case "$1" in
  start) pg_ctl -D .pgdata -o "-p 5440 -k /tmp" -l .pgdata/server.log start ;;
  stop)  pg_ctl -D .pgdata stop ;;
  psql)  shift; db=${1:-telecomm}; shift || true
         exec psql -h localhost -p 5440 -U postgres -d "$db" -v ON_ERROR_STOP=1 "$@" ;;
  *) echo "usage: $0 start|stop|psql [db] [args]"; exit 1 ;;
esac
