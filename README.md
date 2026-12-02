# USV 控制中心 Demo

網頁版無人船控制中心：即時顯示船的位置、航向、速度和電量；在地圖上設定航點；送出啟動、停止、緊急停止等指令；查詢與回放歷史軌跡。船由 ROS 2 模擬節點扮演。

- 需求：[docs/requirements.md](docs/requirements.md)
- 架構：[docs/architecture.md](docs/architecture.md)
- 開發規則：[CLAUDE.md](CLAUDE.md)

## 線上 Demo

部署在 Northflank（免費方案，`us-central`）：**https://http--usv-web--q4zjhs5gzhrv.code.run**

- 帳號：`admin`
- 密碼：mfhKk87FMpmwVhwG。來源`usv-web-env` 的 `ADMIN_PASSWORD`
- 服務與資源：`usv-web`（前端＋後端）、`usv-sim`（ROS 2 模擬船）、`usv-mysql`（MySQL）。推送到 `main` 會自動重建；只改 `docs/` 不會觸發。
- 部署用的映像定義在 `backend/Dockerfile.web`、`backend/Dockerfile.sim`。

## 需求環境

- Windows 11 + [Docker Desktop](https://www.docker.com/products/docker-desktop/)（完整執行）
- Node.js 22 以上（前端開發）
- Python 3.10 以上（不使用 Docker 時的後端開發與測試）

## 快速開始（Docker）

```bash
cp .env.example .env          # 修改裡面的密碼與 JWT_SECRET
docker compose up --build
```

| 網址 | 內容 |
|---|---|
| http://localhost:8080 | 前端 |
| http://localhost:8000/docs | API 文件（Swagger） |
| http://localhost:8000/api/health | 健康檢查 |

預設帳號是 `.env` 中的 `ADMIN_USERNAME`／`ADMIN_PASSWORD`；直接沿用 `.env.example` 時是 `admin`／`change-me-admin`。修改 `ADMIN_PASSWORD` 後重啟後端即生效。

## 基本操作

1. 登入後，在地圖上點選航點，存成任務並上傳航線。
2. 按「啟動」開始航行；可隨時「停止」、「續航」或按緊急停止（E-Stop）。
3. E-Stop 之後要先解除鎖定，並重新上傳航線才能再啟動。
4. 歷史頁面可依時間區間或任務查詢軌跡、圖表與回放。

## 驗收失聯情境

```bash
docker compose stop simulator    # 前端應顯示船失聯（FR-41）；用 docker compose start simulator 恢復
docker compose stop backend      # 船超過 5 秒收不到心跳會自動停船（FR-42）
docker compose start backend
```

## 本機開發（不使用 Docker）

```bash
# 後端（使用 FakeBridge，不需要 ROS）
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"        # macOS/Linux：.venv/bin/pip
BRIDGE_MODE=fake .venv/Scripts/uvicorn app.main:app --reload

# 前端（另開終端機）
cd frontend
npm install
npm run dev                                  # http://localhost:5173，/api 會轉送到 :8000
```

## 測試

完整指令見 [CLAUDE.md](CLAUDE.md#每次修改都要跑測試)。

```bash
docker compose run --rm backend pytest
cd frontend && npm run lint && npm run type-check && npm run test -- --run
```

## 常見問題

- **改了 `.env` 的 MySQL 密碼後後端連不上**：MySQL 帳密只在 volume 第一次建立時設定。可在資料庫內修改密碼，或用 `docker compose down -v` 重建（會清空資料）。
- **模擬節點重啟後航線不見了**：船端狀態不保存，重啟後回到閒置，需要重新上傳航線。
- **後端收不到模擬節點的資料**：先確認兩個容器的 `ROS_DOMAIN_ID` 相同，再參考 architecture.md 第 3 節「已知風險」。
- **`mysql/init` 的腳本沒有執行**：它只會在 volume 第一次建立時執行。執行 `docker compose down -v` 會清空資料庫並重新初始化。
- **Windows 上 shell 腳本出現 `\r` 錯誤**：專案的 `.gitattributes` 已設定 LF；如果是 clone 前就改過的檔案，請轉成 LF。
