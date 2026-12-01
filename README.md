# USV 控制中心 Demo

網頁版無人船控制中心：即時顯示船的位置、航向、速度和電量；在地圖上設定航點；送出啟動、停止、緊急停止等指令；查詢與回放歷史軌跡。船由 ROS 2 模擬節點扮演。

- 需求：[docs/requirements.md](docs/requirements.md)
- 架構：[docs/architecture.md](docs/architecture.md)
- 開發規則：[CLAUDE.md](CLAUDE.md)

> 目前是**專案骨架**：服務可以啟動，但功能尚未實作。搜尋 `TODO` 即可看到待辦項目。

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

預設帳號是 `.env` 中的 `ADMIN_USERNAME`／`ADMIN_PASSWORD`。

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

- **後端收不到模擬節點的資料**：先確認兩個容器的 `ROS_DOMAIN_ID` 相同，再參考 architecture.md 第 3 節「已知風險」。
- **`mysql/init` 的腳本沒有執行**：它只會在 volume 第一次建立時執行。執行 `docker compose down -v` 會清空資料庫並重新初始化。
- **Windows 上 shell 腳本出現 `\r` 錯誤**：專案的 `.gitattributes` 已設定 LF；如果是 clone 前就改過的檔案，請轉成 LF。
