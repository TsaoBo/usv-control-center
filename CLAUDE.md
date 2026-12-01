# CLAUDE.md

USV（無人船）控制中心 demo：Vue 3 + TS 前端、FastAPI 後端（內嵌 rclpy bridge）、MySQL 8、ROS 2 Humble 模擬節點，用 Docker Compose 啟動。

- 需求：[docs/requirements.md](docs/requirements.md)（FR-xx／NFR-xx 編號）
- 架構：[docs/architecture.md](docs/architecture.md)（資料流、狀態機、ROS 介面、QoS、DB schema、API）

動手之前先讀相關章節。實作如果和文件不一致，**先停下來問**，不要自行決定；確定要改的話，程式和文件要一起改。

## 目錄結構

```
frontend/src/   api/  stores/  composables/  components/{map,telemetry,mission,control,history}/  views/  router/  types/
backend/app/    api/  ws/  ros/{protocol,fake_bridge,bridge_node}.py  services/  db/{models,session,repositories}/  schemas/  config.py  main.py
backend/tests/  pytest（使用 FakeBridge）
backend/alembic/
ros2_ws/src/    usv_interfaces/（msg、srv）  usv_simulator/（純 Python 邏輯＋節點＋qos.py）
mysql/init/     MySQL 第一次初始化時執行的腳本（建立 usv_test）
docs/
```

新增檔案要放進上面既有的分類；需要新的頂層資料夾時，先提出來討論。

## 分工與共用契約（給 subagent）

開發會分給多個 subagent 同時進行，每個 subagent 只負責一個區域：

| 區域 | 範圍 |
|---|---|
| frontend | `frontend/` |
| backend | `backend/`（不含 `app/ros/bridge_node.py`） |
| ros | `ros2_ws/`、`backend/app/ros/bridge_node.py` |

- **只修改自己區域的檔案。** 需要別的區域配合時，在回報中寫清楚需要什麼，不要自己去改。
- **★ 共用契約檔不可以順手修改。** 檔頭有 ★ 標記的檔案是跨區域的約定：
  - `usv_interfaces/msg|srv`
  - `usv_simulator/qos.py`
  - `backend/app/schemas/{enums,ws,commands,errors}.py`
  - `backend/app/db/models.py`
  - `backend/app/ros/protocol.py`
  - `frontend/src/types/index.ts`

  只有任務明確要求修改契約時才能改，而且要依規則 8 同步修改所有對應位置。否則先停下來回報。
- 每個任務要寫明對應的 FR／NFR 編號，完成時依下方「每次修改都要跑測試」回報結果。
- 骨架中的 `TODO` 註解就是待辦清單，搜尋 `TODO` 即可找到。

## 架構規則（必須遵守）

1. **前端不碰 ROS。** 前端只透過 `/api/*`（REST）和 `/ws`（WebSocket）與後端溝通。
2. **只有 `backend/app/ros/` 可以 `import rclpy`。** services 只依賴 `Bridge` 介面（Protocol），測試時使用 `FakeBridge`。
3. **rclpy 跑在背景執行緒。** ROS callback 不得直接操作 asyncio 物件或 DB，一律透過 `loop.call_soon_threadsafe` 交回事件迴圈。
4. **分層：api → services → repositories。** 路由只做驗證與轉換；商業規則放在 services；只有 repositories 可以執行 SQL 或存取 ORM session。
5. **狀態機以船端（`usv_simulator/state_machine.py`）為準。** 後端預檢和前端按鈕停用規則，都要和 architecture.md 第 5 節的表一致。
6. **E-Stop 永遠不能被擋。** 不排隊、不做狀態預檢、不加 rate limit，而且任何狀態都要接受。修改指令相關程式時，一定要確認這條仍然成立，並有測試涵蓋。
7. **指令走 REST（`POST /api/commands`），不走 WebSocket。** WebSocket 只負責伺服器推送。
8. **介面同步修改。** 改動任何訊息格式時，以下地方必須一起更新：
   - `usv_interfaces` 的 msg／srv
   - `backend/app/schemas/`
   - `frontend/src/types/`
   - `docs/architecture.md`
9. **QoS 只能在 `usv_simulator/qos.py` 定義**，bridge 匯入同一份設定，不可以在其他地方另寫一份。
10. **DB schema 只能透過 Alembic 遷移修改**，不可以手動改表，也不可以在程式裡用 `create_all`。
11. **時間一律用 UTC 儲存與傳輸**（ISO 8601，帶 `Z`），只在前端顯示時轉換成當地時間。
12. **機密資訊放在 `.env`**（不進版控），並同步更新 `.env.example`。

## 程式風格

### TypeScript／Vue
- `tsconfig` 開啟 `strict`；不使用 `any`（真的需要時寫註解說明原因）。
- 只使用 `<script setup lang="ts">` + Composition API；狀態管理用 Pinia（setup store 寫法）。
- 元件用 PascalCase 檔名（`VesselMap.vue`）；composable 用 `useXxx.ts`；store 檔名為小寫名詞（`vessel.ts`）。
- 元件不直接呼叫 axios，透過 `api/` 或 store。
- ESLint + Prettier（2 空格、單引號、不加分號），以設定檔為準。
- 介面文字使用繁體中文；程式碼識別字使用英文。

### Python（後端與 ROS）
- Python 3.10（Humble 內建）；所有函式都要寫型別註解。
- 使用 ruff 做 lint 和格式化（行寬 100）。
- FastAPI 路由用 `async def`；請求和回應都用 Pydantic v2 模型，不回傳 ORM 物件。
- 使用 SQLAlchemy 2.0 寫法（`select()`、`Mapped[]`）。
- 設定只從 `app/config.py`（pydantic-settings）讀取，不在其他地方讀 `os.environ`。
- 命名：模組和函式用 snake_case，類別用 PascalCase，常數用 UPPER_SNAKE。
- 使用 `logging`，不要用 `print`。

### 通用
- 註解寫「為什麼」，不寫「做了什麼」。
- 不留下註解掉的程式碼或未使用的 import。
- Commit message：`<type>(<scope>): <摘要>`，例如 `feat(backend): add E-Stop retry`。
  - type：feat、fix、refactor、test、docs、chore
  - scope：frontend、backend、ros、db、docs

## 每次修改都要跑測試

**任何程式碼修改完成後，都必須執行受影響部分的測試與檢查，並在回覆中回報結果**，包含通過或失敗的數量；失敗時要附上錯誤摘要。

- 測試失敗時，修好再繼續，**不可以跳過、刪除或註解掉測試來讓它通過**。
- 如果你判斷某個測試本身是錯的，先說明理由並詢問。
- 新功能或修 bug 時，要一起新增或更新測試。

| 改到哪裡 | 要跑的指令 |
|---|---|
| `backend/` | `docker compose run --rm backend bash -c "ruff check . && ruff format --check . && pytest"` |
| `frontend/` | `cd frontend && npm run lint && npm run type-check && npm run test -- --run` |
| `ros2_ws/` | `docker compose run --rm backend bash -c "cd /ros2_ws && colcon build && colcon test && colcon test-result --verbose"` |
| `usv_interfaces` 或訊息格式 | 以上三組**全部**都要跑 |
| `alembic/` 遷移 | 後端測試，再加上 `docker compose run --rm backend alembic upgrade head` |
| 只改 `docs/`、`*.md` | 不必跑測試，但要確認 Mermaid 語法正確 |

**沒有 Docker 時**，可以先跑不依賴 ROS 和 MySQL 的部分，但回報時要寫明「ROS／DB 部分未驗證」：

```bash
cd backend && python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"    # 第一次（Windows 路徑）
cd backend && .venv/Scripts/ruff check . && .venv/Scripts/ruff format --check . && .venv/Scripts/pytest
cd ros2_ws/src/usv_simulator && ../../../backend/.venv/Scripts/python -m pytest test   # 純 Python 邏輯
```

如果環境無法執行，例如 Docker 沒有啟動，要明確說「未執行測試」以及原因，**不能說「應該會過」**。

## 常用指令

```bash
cp .env.example .env              # 第一次使用
docker compose up --build         # 啟動全部：前端 http://localhost:8080，API 文件 http://localhost:8000/docs
docker compose stop simulator     # 測試失聯（FR-41）
docker compose stop backend       # 測試船端心跳逾時自動停船（FR-42）
cd frontend && npm run dev        # 前端開發模式（Vite proxy 轉送到 :8000）
cd backend && BRIDGE_MODE=fake .venv/Scripts/uvicorn app.main:app --reload   # 不需要 ROS 的後端
```
