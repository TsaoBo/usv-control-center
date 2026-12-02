#!/bin/bash
# Northflank Service 1 的後端啟動腳本。
# Northflank 的 MySQL addon 提供分開的 host／帳號／密碼，而後端只讀 DATABASE_URL，
# 所以這裡組出 aiomysql 格式的連線字串；密碼要 URL 編碼，避免特殊字元破壞網址。
set -e
if [ -n "$DB_HOST" ] && [ -z "$DATABASE_URL" ]; then
  DATABASE_URL="$(python3 - <<'PY'
import os
from urllib.parse import quote

e = os.environ
user = quote(e["DB_USERNAME"], safe="")
password = quote(e["DB_PASSWORD"], safe="")
print(f"mysql+aiomysql://{user}:{password}@{e['DB_HOST']}:{e.get('DB_PORT', '3306')}/{e['DB_DATABASE']}")
PY
)"
  export DATABASE_URL
fi
alembic upgrade head
exec uvicorn app.main:app --host 127.0.0.1 --port 8000
