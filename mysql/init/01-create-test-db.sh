#!/bin/bash
# 建立 pytest 使用的 usv_test 資料庫，並授權給一般使用者。
# 只會在 mysql-data volume 第一次初始化時執行。
set -e
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
CREATE DATABASE IF NOT EXISTS usv_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
GRANT ALL PRIVILEGES ON usv_test.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
