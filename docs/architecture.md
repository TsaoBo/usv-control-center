# USV 控制中心 Demo：系統架構

> 版本：v0.1（2026-12-01）
> 需求來源：[requirements.md](requirements.md)（文中的 FR-xx／NFR-xx 編號都對應那份文件）
>
> 每一節最後都有 **💡 為什麼這樣設計？**，用白話說明理由與代價，給第一次接觸 ROS 2 或即時系統的人看。

---

## 1. 全貌：系統由哪些部分組成

```mermaid
flowchart LR
    subgraph Browser["瀏覽器（Vue 3）"]
        UI["地圖 / 儀表 / 控制按鈕 / 歷史"]
    end

    subgraph Backend["backend 容器（FastAPI + rclpy）"]
        API["REST API<br/>/api/*"]
        WS["WebSocket Hub<br/>/ws"]
        SVC["Services<br/>指令 / 任務 / 告警 / 紀錄"]
        BR["Bridge Node<br/>（rclpy，背景執行緒）"]
    end

    subgraph Sim["simulator 容器（ROS 2）"]
        SN["USV 模擬節點<br/>狀態機 + 運動學 + 電池"]
    end

    DB[("MySQL 8")]

    UI -- "HTTP（JSON）" --> API
    UI <-- "WebSocket 5Hz" --> WS
    API --> SVC
    SVC --> BR
    BR --> SVC
    SVC --> WS
    SVC --> DB
    BR <-- "ROS 2 topics / services（DDS）" --> SN
```

整體分成四個部分：

| 部分 | 做什麼 | 比喻 |
|---|---|---|
| **模擬節點** | 假裝自己是一艘船：收到航點就開過去、會耗電、會回報位置 | 船本身 |
| **Bridge Node** | 在後端裡，負責「說 ROS 2 的語言」，把船的資料轉交給後端其他部分 | 翻譯員 |
| **FastAPI 後端** | 驗證身分、檢查指令是否合法、存資料庫、把資料推給瀏覽器 | 控制塔 |
| **Vue 前端** | 給人看、給人按的畫面 | 駕駛艙螢幕 |

**💡 為什麼這樣設計？**
- **瀏覽器不直接連 ROS 2。** ROS 2 走的是 DDS 協定，瀏覽器無法直接使用。就算透過 rosbridge 這類工具硬接，也等於把船的控制權直接暴露在網頁上，無法做登入驗證和指令檢查。中間隔一層後端，所有指令都會先經過「控制塔」審核。
- **Bridge 放在 FastAPI 程序裡面，不另外開一個服務。** 這樣少一個要部署、要監控的元件，資料在記憶體中直接傳遞，不必再經過一次網路。代價是後端容器必須安裝 ROS 2（所以用 `ros:humble` 當基底映像），而且要小心處理執行緒（見第 4 節）。
- **模擬節點和後端放在不同容器。** 這樣才模擬得出「船和岸上是兩台機器」：可以單獨關掉其中一邊，測試失聯行為（FR-41、FR-42）。

---

## 2. 目錄結構

```
usv-control-center/
├─ CLAUDE.md                  給 AI 助手與開發者的專案規則
├─ README.md                  啟動說明
├─ docker-compose.yml         一次啟動所有服務
├─ .env.example               環境變數範本（複製成 .env 使用）
├─ mysql/init/                MySQL 第一次初始化時執行（建立測試用的 usv_test）
├─ docs/
│  ├─ requirements.md
│  └─ architecture.md
├─ frontend/                  Vite + Vue 3 + TypeScript
│  ├─ nginx.conf              正式模式：提供靜態檔，並把 /api、/ws 轉給後端
│  └─ src/
│     ├─ api/                 REST 呼叫（axios 封裝，自動帶 JWT）
│     ├─ stores/              Pinia 狀態：auth、vessel、mission、history
│     ├─ composables/         useTelemetrySocket（WebSocket 連線與重連）
│     ├─ components/
│     │  ├─ map/              VesselMap、VesselMarker、WaypointLayer、TrackLayer
│     │  ├─ telemetry/        GaugePanel、LinkIndicator、AlertBar
│     │  ├─ mission/          WaypointEditor、MissionList
│     │  ├─ control/          ControlPanel、EStopButton
│     │  └─ history/          HistoryQuery、PlaybackTimeline、TelemetryChart
│     ├─ views/               LoginView、MonitorView、HistoryView
│     └─ types/               與後端共用的資料型別（手動維持一致）
├─ backend/                   FastAPI + rclpy
│  ├─ Dockerfile              基底：ros:humble；也會建置 ros2_ws
│  ├─ pyproject.toml
│  ├─ alembic/                資料庫版本遷移
│  ├─ app/
│  │  ├─ main.py              建立 app、啟動／關閉 bridge 與背景工作
│  │  ├─ config.py            讀取環境變數（pydantic-settings）
│  │  ├─ api/                 路由：auth、vessel、missions、commands、history
│  │  ├─ ws/hub.py            管理 WebSocket 連線、廣播
│  │  ├─ ros/                 protocol.py（Bridge 介面）、fake_bridge.py（測試用）、
│  │  │                       bridge_node.py（★ 唯一會 import rclpy 的地方）
│  │  ├─ services/            command_service、mission_service、history_service、auth_service、
│  │  │                       telemetry_recorder、alert_service、vessel_state
│  │  ├─ db/                  models.py、session.py、repositories/
│  │  └─ schemas/             Pydantic v2：請求／回應格式
│  └─ tests/                  pytest；使用 FakeBridge，不需要 ROS
└─ ros2_ws/src/
   ├─ usv_interfaces/         自訂訊息（ament_cmake 套件）
   │  ├─ msg/  Telemetry.msg  Status.msg  Waypoint.msg
   │  └─ srv/  SetMission.srv  Command.srv
   └─ usv_simulator/          模擬節點（ament_python 套件）
      ├─ usv_simulator/  simulator_node.py  state_machine.py  kinematics.py  battery.py  qos.py
      └─ test/
```

**💡 為什麼這樣設計？**
- **依「技術邊界」切成三個頂層資料夾**（frontend／backend／ros2_ws），每個資料夾各自有建置工具：npm、pip、colcon，互不干擾。
- **後端分成 api → services → repositories 三層。** api 只負責「收請求、回結果」；services 放規則，例如「鎖定時不能啟動」；repositories 只負責「怎麼存取資料庫」。這樣規則可以單獨測試，換資料庫也不會影響規則。
- **`ros/` 是唯一碰 rclpy 的地方。** services 只認得一個抽象的 `Bridge` 介面，測試時換成 `FakeBridge`，就能在沒有安裝 ROS 的電腦上跑 pytest。
- **模擬節點把 `state_machine.py`、`kinematics.py`、`battery.py` 拆成純 Python 檔。** 它們不依賴 ROS，可以直接用 pytest 測試；`simulator_node.py` 只負責接上 ROS。

---

## 3. 部署（Docker Compose）

```mermaid
flowchart TB
    User["操作員瀏覽器<br/>http://localhost:8080"]

    subgraph Compose["docker compose（同一個網路 usv-net）"]
        FE["frontend<br/>nginx:alpine<br/>:8080"]
        BE["backend<br/>ros:humble + FastAPI<br/>:8000"]
        SIM["simulator<br/>同 backend 映像<br/>ros2 run usv_simulator"]
        MY[("mysql<br/>mysql:8.0<br/>:3306<br/>volume: mysql-data")]
    end

    User --> FE
    FE -- "/api、/ws 反向代理" --> BE
    BE -- "SQL" --> MY
    BE <-- "DDS（ROS_DOMAIN_ID=42）" --> SIM
```

| 服務 | 映像 | 對外連接埠 | 備註 |
|---|---|---|---|
| frontend | 多階段建置：node:22 → nginx:alpine | 8080 | 開發時改用 `npm run dev`（Vite 的 proxy 設定和 nginx 相同） |
| backend | 自建，基底 `ros:humble` | 8000 | 啟動時先執行 `alembic upgrade head` |
| simulator | 與 backend 相同映像（`usv-ros:dev`），不同啟動指令 | 無 | |
| mysql | `mysql:8.0` | 3306（只供開發除錯） | 用 healthcheck 確認啟動完成後，backend 才開始啟動 |

**💡 為什麼這樣設計？**
- **用 Docker 是因為 ROS 2 Humble 只正式支援 Ubuntu 22.04。** 你的電腦是 Windows，用容器就不必另外安裝 Linux。
- **前端透過 nginx 轉發 `/api`、`/ws`。** 對瀏覽器來說，所有東西都來自同一個網址（同源），不用處理 CORS 跨域問題。
- **backend 和 simulator 共用同一個映像。** 自訂訊息 `usv_interfaces` 只要編譯一次，兩邊用的版本也一定相同。
- **`BRIDGE_MODE=fake` 可以不裝 ROS 就啟動後端。** 後端改用 `FakeBridge`，方便在 Windows 本機開發 API 和跑測試；要和船通訊時，一定要用 `ros` 模式在 Docker 中執行。
- **已知風險：** ROS 2 預設用「多播」讓節點互相找到對方（discovery）。在 Docker 的自訂 bridge 網路上通常沒問題，但少數環境會失敗。備案是改設定 Fast DDS 的 unicast peers；如果還是不行，就把模擬節點和後端放在同一個容器執行。

---

## 4. 資料流

### 4.1 遙測：船 → 瀏覽器、資料庫

```mermaid
sequenceDiagram
    autonumber
    participant SIM as 模擬節點
    participant BR as Bridge（ROS 執行緒）
    participant VS as VesselState（asyncio）
    participant HUB as WebSocket Hub
    participant REC as TelemetryRecorder
    participant DB as MySQL
    participant UI as Vue

    loop 每 200ms（5Hz）
        SIM->>BR: /usv/telemetry
        BR->>VS: loop.call_soon_threadsafe(update)
        VS->>HUB: 最新遙測
        HUB-->>UI: {"type":"telemetry", ...}
    end
    loop 每 1 秒（1Hz）
        REC->>VS: 讀取最新一筆
        REC->>DB: INSERT telemetry
    end
    SIM->>BR: /usv/status（狀態改變時）
    BR->>VS: 更新狀態
    VS->>HUB: {"type":"status", ...}
```

步驟說明：
1. 模擬節點每 200ms 發布一次 `/usv/telemetry`。
2. Bridge 收到後，**不在 ROS 執行緒處理**，而是用 `call_soon_threadsafe` 把資料交給 FastAPI 的事件迴圈（asyncio）。
3. `VesselState` 保存「目前最新的船況」，並通知 Hub 推送給所有已連線的瀏覽器。
4. `TelemetryRecorder` 是另一個背景工作，每秒拿一次最新船況寫進資料庫。
5. `alert_service` 監聽 `VesselState` 的變化，判斷低電量和失聯（超過 3 秒沒收到資料），產生 `alert` 訊息並寫入 `events` 表。

**💡 為什麼這樣設計？**
- **為什麼 rclpy 要放在背景執行緒？** FastAPI 跑在 asyncio 的事件迴圈上，rclpy 也需要自己的迴圈（`executor.spin()`）一直轉。兩個迴圈不能擠在同一條執行緒，否則其中一個會卡住另一個。所以讓 rclpy 在背景執行緒轉，收到資料再「投遞」回 asyncio。`call_soon_threadsafe` 就是 asyncio 提供的、跨執行緒安全投遞的方法。
- **為什麼推播 5Hz，寫資料庫卻只寫 1Hz？** 畫面更新太慢，船看起來會一跳一跳的，5Hz 已經夠順。歷史查詢則不需要那麼細：船速 3 m/s，每秒一個點，間隔最多 3 公尺，畫成軌跡已經很精確。每天的資料量是 86,400 筆，而不是 432,000 筆，查詢會快很多。
- **為什麼有 `VesselState` 這個「最新值」的中繼站？** 把「收資料」和「用資料」分開。推播、寫資料庫、告警判斷各自用自己的節奏讀取，其中一個變慢也不會拖累其他。新連上的瀏覽器也能立刻拿到最新船況，不必等下一筆資料。

### 4.2 指令：瀏覽器 → 船

```mermaid
sequenceDiagram
    autonumber
    participant UI as Vue
    participant API as POST /api/commands
    participant CS as CommandService
    participant BR as Bridge
    participant SIM as 模擬節點
    participant DB as MySQL

    UI->>API: {"type":"STOP"} + JWT
    API->>CS: execute(STOP)
    CS->>CS: 預檢：目前狀態允許 STOP 嗎？
    alt 預檢不通過
        CS->>DB: INSERT commands(accepted=false)
        CS-->>UI: 409 + 原因
    else 預檢通過
        CS->>BR: call /usv/command（逾時 1 秒）
        BR->>SIM: Command.Request(STOP)
        SIM->>SIM: 狀態機再次檢查並切換狀態
        SIM-->>BR: accepted, message, state
        BR-->>CS: 結果
        CS->>DB: INSERT commands(accepted, latency_ms)
        CS-->>UI: 200 + 結果
    end
```

**E-Stop 走特別路線：**

```mermaid
sequenceDiagram
    autonumber
    participant UI as Vue
    participant CS as CommandService
    participant BR as Bridge
    participant SIM as 模擬節點

    UI->>CS: {"type":"ESTOP"}
    Note over CS: 跳過預檢，不排隊
    loop 每 200ms 重送，最多 2 秒
        CS->>BR: call /usv/command(ESTOP)
        BR->>SIM: ESTOP
        SIM-->>BR: accepted（推力立即歸零）
    end
    BR-->>CS: 成功或 2 秒內都失敗
    CS-->>UI: 結果（失敗時畫面顯示紅色「E-Stop 未確認」）
```

**💡 為什麼這樣設計？**
- **為什麼指令用 ROS 2 service，而不是 topic？** topic 像廣播，送出去就不管了，不知道對方有沒有收到。service 像打電話，一定會得到回覆（接受或拒絕，以及原因）。控制指令一定要知道結果，所以用 service（FR-36）。
- **為什麼後端和船端都要檢查狀態？** 後端先做預檢，可以快速回應明顯不合法的請求，例如在鎖定時按啟動。但真正的狀態在船上：網路延遲期間，船的狀態可能已經改變。所以船端必須再檢查一次，並以船端的結果為準。
- **為什麼 E-Stop 跳過預檢？** 緊急時「多停一次」沒有壞處，「沒停到」才是災難。所以 E-Stop 在任何狀態都能送；萬一沒收到回覆，就自動重送（NFR-04）。

### 4.3 心跳與失聯

- Bridge 每 500ms 發布 `/usv/heartbeat`。模擬節點超過 5 秒沒收到心跳，就自己執行 STOP（FR-42）。
- 後端超過 3 秒沒收到 `/usv/telemetry`，就判定「船失聯」，透過 WebSocket 推送 `link` 訊息。前端也會自己計時，WebSocket 斷線超過 3 秒就顯示失聯（FR-41）。

**💡 為什麼這樣設計？** 失聯時「誰來決定停船」很重要。岸上不能依靠「送一個停止指令」，因為已經失聯，送不到。所以停船的決定必須由船自己做：船一直確認「岸上還在」（心跳），一旦聽不到就自保。這是真實無人載具常見的 fail-safe 設計。

---

## 5. 船的狀態機

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> RUNNING: START（需已上傳航線）
    RUNNING --> PAUSED: STOP / 低電量 / 心跳逾時
    PAUSED --> RUNNING: RESUME
    RUNNING --> IDLE: 非循環任務走完最後一點
    IDLE --> ESTOP_LOCKED: ESTOP
    RUNNING --> ESTOP_LOCKED: ESTOP
    PAUSED --> ESTOP_LOCKED: ESTOP
    ESTOP_LOCKED --> IDLE: RESET_ESTOP
```

| 狀態 | 中文 | 推力 | 可接受的指令 |
|---|---|---|---|
| IDLE | 待命 | 0 | START、ESTOP、上傳航線 |
| RUNNING | 航行中 | 依航點速度 | STOP、ESTOP |
| PAUSED | 暫停 | 減速至 0 | RESUME、ESTOP |
| ESTOP_LOCKED | E-Stop 鎖定 | 立即 0 | RESET_ESTOP、ESTOP（重複按也接受） |

狀態與資料庫中任務狀態（`missions.status`）的對應：
- START：任務狀態 DRAFT → RUNNING
- STOP / RESUME：任務狀態在 RUNNING 和 PAUSED 之間切換
- 走完最後一點：任務狀態 → COMPLETED
- ESTOP：任務狀態 → ABORTED

**💡 為什麼這樣設計？**
- **用明確的狀態機，而不是一堆 if。** 所有「什麼時候能做什麼」都集中在一張表，前端停用按鈕、後端預檢、船端檢查，三邊都照同一張表執行，不會互相矛盾。
- **STOP 和 ESTOP 刻意設計成不同結果。** STOP 是正常操作，所以保留進度，之後可以續航；ESTOP 代表「有事發生」，所以強制鎖定，一定要有人確認過才能解除。這可以避免誤觸啟動。
- **低電量和失聯觸發的是 STOP，不是 ESTOP。** 這兩種是可預期的狀況，問題排除後可以直接續航，不必走解鎖流程。

---

## 6. ROS 2 介面與 QoS

### 6.1 Topic 與 Service

| 名稱 | 種類／型別 | 方向 | 頻率 | QoS |
|---|---|---|---|---|
| `/usv/telemetry` | topic `usv_interfaces/msg/Telemetry` | sim → bridge | 5Hz | BEST_EFFORT、VOLATILE、KEEP_LAST(5) |
| `/usv/status` | topic `usv_interfaces/msg/Status` | sim → bridge | 狀態改變時，另外每 1 秒一次 | RELIABLE、TRANSIENT_LOCAL、KEEP_LAST(1) |
| `/usv/heartbeat` | topic `std_msgs/msg/Header` | bridge → sim | 2Hz | BEST_EFFORT、VOLATILE、KEEP_LAST(1) |
| `/usv/set_mission` | service `usv_interfaces/srv/SetMission` | bridge → sim | 按需 | service 預設 |
| `/usv/command` | service `usv_interfaces/srv/Command` | bridge → sim | 按需 | service 預設 |

### 6.2 訊息定義

```text
# msg/Telemetry.msg
builtin_interfaces/Time stamp
float64 latitude
float64 longitude
float32 heading_deg      # 0 = 正北，順時針
float32 speed_mps
float32 battery_pct      # 0–100

# msg/Status.msg
uint8 IDLE=0
uint8 RUNNING=1
uint8 PAUSED=2
uint8 ESTOP_LOCKED=3
builtin_interfaces/Time stamp
uint8 state
int32 mission_id         # -1 表示沒有任務
int32 current_waypoint   # 正在前往的航點序號，-1 表示沒有
bool  is_loop
string reason            # 最近一次狀態改變的原因，例如 "low_battery"

# msg/Waypoint.msg
float64 latitude
float64 longitude
float32 speed_mps
float32 hold_sec

# srv/SetMission.srv
int32 mission_id
bool  is_loop
usv_interfaces/Waypoint[] waypoints
---
bool   accepted
string message

# srv/Command.srv
uint8 START=1
uint8 STOP=2
uint8 RESUME=3
uint8 ESTOP=4
uint8 RESET_ESTOP=5
uint8 command
---
bool   accepted
string message
uint8  state             # 執行後的狀態
```

### 6.3 QoS 白話說明

QoS（Quality of Service）是 ROS 2 用來設定「這條通道要多可靠」的參數。最常調整的三項：

| 參數 | 選項 | 白話意思 |
|---|---|---|
| Reliability | RELIABLE / BEST_EFFORT | 掉封包時要不要重送 |
| Durability | TRANSIENT_LOCAL / VOLATILE | 晚加入的訂閱者能不能拿到「之前發過的最後幾筆」 |
| History depth | KEEP_LAST(n) | 最多暫存幾筆 |

**💡 為什麼這樣設計？**
- **telemetry 用 BEST_EFFORT：** 位置每 200ms 就有新的一筆，舊的掉了就算了，重送反而會讓過時資料塞住新資料。這類「感測器型」資料的慣例就是 best effort（ROS 2 內建的 `qos_profile_sensor_data` 也是這樣設定）。
- **status 用 RELIABLE + TRANSIENT_LOCAL：** 狀態改變很少發生，但每一次都很重要，例如「已進入 E-Stop 鎖定」絕對不能漏掉。TRANSIENT_LOCAL 讓後端重新啟動後，一訂閱就能立刻拿到船目前的狀態，不必等下一次改變。另外每秒重發一次，作為雙重保險。
- **heartbeat 用 BEST_EFFORT、KEEP_LAST(1)：** 心跳只在乎「最近有沒有收到」，不需要每一次都送達。
- **注意：** 發布端和訂閱端的 QoS 必須相容。例如發布端是 BEST_EFFORT、訂閱端卻要求 RELIABLE，就**完全收不到資料，而且不會報錯**。所以 QoS 設定集中寫在 `usv_simulator/qos.py`，bridge 也從這裡匯入，兩邊共用同一份設定。

---

## 7. 資料庫 Schema

MySQL 8.0、InnoDB、`utf8mb4`。時間一律存 UTC，到前端才轉成當地時間。

```mermaid
erDiagram
    users ||--o{ missions : "建立"
    users ||--o{ commands : "下達"
    missions ||--|{ mission_waypoints : "包含"
    missions ||--o{ telemetry : "執行時記錄"
    missions ||--o{ commands : "相關指令"
    missions ||--o{ events : "相關事件"

    users {
        int id PK
        varchar username UK
        varchar password_hash
        datetime created_at
    }
    missions {
        int id PK
        varchar name
        bool is_loop
        enum status "DRAFT RUNNING PAUSED COMPLETED ABORTED"
        int created_by FK
        int cloned_from FK "可為空"
        datetime created_at
        datetime started_at "可為空"
        datetime ended_at "可為空"
    }
    mission_waypoints {
        int id PK
        int mission_id FK
        int seq "從 0 開始"
        decimal lat "DECIMAL(10,7)"
        decimal lon "DECIMAL(10,7)"
        float speed_mps
        float hold_sec
    }
    telemetry {
        bigint id PK
        datetime ts "DATETIME(3)"
        int mission_id FK "可為空"
        decimal lat
        decimal lon
        float heading_deg
        float speed_mps
        float battery_pct
        enum state
    }
    commands {
        int id PK
        datetime ts "DATETIME(3)"
        int user_id FK
        int mission_id FK "可為空"
        enum command "START STOP RESUME ESTOP RESET_ESTOP"
        bool accepted
        varchar message
        int latency_ms
    }
    events {
        int id PK
        datetime ts "DATETIME(3)"
        enum type "LOW_BATTERY BATTERY_CRITICAL LINK_LOST LINK_RESTORED AUTO_STOP"
        enum level "INFO WARN CRITICAL"
        varchar message
        int mission_id FK "可為空"
    }
```

**索引：**
- `mission_waypoints`：`UNIQUE(mission_id, seq)`
- `telemetry`：`INDEX(ts)`、`INDEX(mission_id, ts)`
- `commands`：`INDEX(mission_id, ts)`、`INDEX(ts)`
- `events`：`INDEX(mission_id, ts)`、`INDEX(ts)`

**💡 為什麼這樣設計？**
- **每一次執行都是一筆獨立的 mission。** 如果同一條航線跑了三次，卻共用同一筆 mission，三次的軌跡就會混在一起，「依任務查詢」（FR-51）就不準了。所以已經執行過的任務會鎖住；想再跑一次，就「複製成新草稿」，`cloned_from` 記錄它從哪裡複製來。
- **航點獨立成 `mission_waypoints` 表，不塞成一個 JSON 欄位。** 這樣每個欄位都有型別和範圍檢查，`seq` 也能用唯一索引防止重複。
- **經緯度用 `DECIMAL(10,7)`。** 小數點後 7 位大約是 1 公分的精度，而且不會有浮點誤差。
- **`ts` 用 `DATETIME(3)`。** 精確到毫秒，指令延遲和事件先後順序才排得出來。
- **為什麼要建 `(mission_id, ts)` 複合索引？** 最常見的查詢是「某個任務、依時間排序的所有點」。複合索引讓資料庫直接跳到那一段讀取，不必掃描整張表。資料量到幾百萬筆時，查詢速度會差上百倍。
- **用 Alembic 管理 schema 變更。** 每次改表都寫成一個遷移檔，有版本紀錄，任何人用 `alembic upgrade head` 都能得到一模一樣的資料庫。

---

## 8. API 清單

Base URL：`/api`。除了標示「公開」的端點以外，都要帶 `Authorization: Bearer <JWT>`。

### 8.1 REST

| 方法 | 路徑 | 說明 | 對應需求 |
|---|---|---|---|
| POST | `/api/auth/login` | 公開。`{username, password}` → `{access_token, expires_at}` | FR-01 |
| GET | `/api/health` | 公開。回傳後端、DB、船的連線狀態 | — |
| GET | `/api/vessel/state` | 最新遙測、狀態、連線狀態 | FR-11, 14 |
| GET | `/api/missions` | 任務列表，可用 `?status=` 篩選，支援分頁 | FR-23, 51 |
| POST | `/api/missions` | 建立草稿（包含航點） | FR-20–23 |
| GET | `/api/missions/{id}` | 單一任務與航點 | FR-23 |
| PUT | `/api/missions/{id}` | 修改草稿（包含航點）；非草稿回傳 409 | FR-23 |
| DELETE | `/api/missions/{id}` | 刪除草稿；非草稿回傳 409 | FR-23 |
| POST | `/api/missions/{id}/clone` | 複製成新草稿 | FR-24 |
| POST | `/api/missions/{id}/upload` | 送到船上（呼叫 `/usv/set_mission`）；船不在待命時回傳 409 | FR-25 |
| POST | `/api/commands` | `{type: START\|STOP\|RESUME\|ESTOP\|RESET_ESTOP}` → `{accepted, message, state, latency_ms}` | FR-30–36 |
| GET | `/api/missions/{id}/commands` | 該任務的指令紀錄 | FR-54 |
| GET | `/api/events` | `?from=&to=&mission_id=` 告警事件 | FR-43, 54 |
| GET | `/api/history/telemetry` | `?from=&to=` 或 `?mission_id=`，另有 `&max_points=2000` | FR-50–53, 55 |

**錯誤格式統一為：**

```json
{ "error": { "code": "INVALID_STATE", "message": "鎖定中，無法啟動" } }
```

HTTP 狀態碼：400 參數錯誤、401 未登入、404 找不到、409 狀態不允許、504 船端逾時。

### 8.2 WebSocket

連線方式：`ws://<host>/ws?token=<JWT>`。

伺服器推送的訊息都有 `type` 欄位：

```jsonc
// 5Hz
{ "type": "telemetry", "ts": "2026-12-01T03:00:00.200Z", "lat": 25.16, "lon": 121.78,
  "heading_deg": 87.5, "speed_mps": 2.01, "battery_pct": 76.3 }
// 狀態改變時，以及剛連上時
{ "type": "status", "state": "RUNNING", "mission_id": 12, "current_waypoint": 2, "is_loop": true, "reason": "" }
// 告警
{ "type": "alert", "event": "LOW_BATTERY", "level": "WARN", "message": "電量低於 20%" }
// 連線狀態改變時
{ "type": "link", "vessel_connected": false }
```

用戶端只需要每 10 秒送一次 `{"type":"ping"}`；**指令不走 WebSocket**，一律使用 `POST /api/commands`。

**💡 為什麼這樣設計？**
- **即時資料用 WebSocket，其他都用 REST。** 遙測是「伺服器一直主動推送」，適合 WebSocket；指令和查詢是「一問一答」，REST 比較簡單，有現成的狀態碼、驗證和文件（FastAPI 會自動產生 `/docs`）。
- **為什麼指令不走 WebSocket？** 用 REST 時，每個指令都有自己的回應，前端很容易知道「這個按鈕的結果是什麼」。如果走 WebSocket，就要自己設計請求編號來配對回覆，容易出錯。
- **WebSocket 的 token 放在網址參數。** 瀏覽器的 WebSocket API 不能自訂 header，這是常見的做法。代價是 token 可能出現在伺服器日誌，所以 nginx 要設定成不記錄這段網址參數。
- **歷史查詢在後端降採樣。** 24 小時有 86,400 個點，全部送到瀏覽器會很卡；平均挑出 2000 個點，畫出來的形狀幾乎一樣。

---

## 9. 前端結構

```mermaid
flowchart TB
    subgraph Views
        LV["LoginView"]
        MV["MonitorView"]
        HV["HistoryView"]
    end
    subgraph Stores["Pinia Stores"]
        AS["auth"]
        VS["vessel（即時船況）"]
        MS["mission（編輯中的航線）"]
        HS["history（查詢結果與回放時間）"]
    end
    SOCK["useTelemetrySocket"]
    API["api/（axios）"]

    MV --> VS
    MV --> MS
    HV --> HS
    LV --> AS
    SOCK --> VS
    VS --> API
    MS --> API
    HS --> API
    AS --> API
```

- `useTelemetrySocket`：登入後建立 WebSocket 連線，斷線時以 1s、2s、4s…最多 10s 的間隔自動重連，收到訊息就更新 `vessel` store。
- 地圖元件只讀 store，不自己呼叫 API。
- 按鈕的啟用／停用由 `vessel.state` 透過一張和第 5 節相同的「允許指令表」計算出來。

**💡 為什麼這樣設計？**
- **資料集中放在 Pinia store。** 地圖、儀表、按鈕都需要同一份船況。放在 store 裡，大家讀同一份資料，不會出現「地圖說在跑、按鈕說已停」的不一致。
- **元件只負責顯示，資料來源交給 store 和 composable。** 這樣元件很容易用假資料測試（Vitest），也能單獨調整外觀。

---

## 10. 測試策略

| 層級 | 工具 | 測什麼 |
|---|---|---|
| 模擬節點邏輯 | pytest（colcon test） | 狀態機轉換表、抵達判定、電量消耗、心跳逾時 |
| 後端 | pytest + httpx + FakeBridge | API 權限、指令預檢、E-Stop 重送、任務 CRUD 規則、降採樣、告警觸發 |
| 前端 | Vitest + Vue Test Utils | ControlPanel 依狀態停用按鈕、EStopButton、WaypointEditor 增刪排序、PlaybackTimeline |
| 手動驗收 | 瀏覽器 | 依 requirements.md 第 6 節逐項確認 |

後端測試連到 Compose 裡 MySQL 的另一個資料庫 `usv_test`，每個測試結束後 rollback，不會影響開發資料。
