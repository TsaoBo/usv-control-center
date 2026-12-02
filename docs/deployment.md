# 部署到 Oracle Cloud Always Free

整套 compose（MySQL、後端＋rclpy、模擬船、前端）跑在一台免費 VM 上，由 Caddy 提供 HTTPS。
這份文件只涵蓋部署；系統本身見 [architecture.md](architecture.md)。

## 1. 建立 VM

1. 註冊 Oracle Cloud（需要信用卡驗證，不會扣款）。**Home region 選定後無法更改**，免費額度的機型有時缺貨，建議選容量較充足的區域。
2. Compute → Create instance：
   - Image：**Ubuntu 22.04**
   - Shape：**VM.Standard.A1.Flex**（Ampere ARM），給 2 OCPU／12 GB 即可。不要選 `E2.1.Micro`（只有 1 GB，跑不動 ROS 映像建置）。
   - 下載 SSH 私鑰。
3. 網路：VCN 的 Security List 加入 Ingress 規則，放行 TCP **80** 與 **443**（來源 `0.0.0.0/0`）。**不要**放行 3306、8000、8080。

## 2. 網域

Caddy 需要網域才能申請憑證。免費做法：到 [DuckDNS](https://www.duckdns.org) 建立 `xxx.duckdns.org`，指向 VM 的公開 IP。

## 3. 設定 VM

```bash
ssh -i <私鑰> ubuntu@<公開 IP>

# Oracle 的 Ubuntu 映像預設用 iptables 擋住 80/443，要另外放行
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save

# 安裝 Docker（需要 Compose v2.24 以上）
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu   # 重新登入後生效
```

## 4. 部署

```bash
git clone <你的 repo 網址> usv-control-center && cd usv-control-center
cp .env.example .env
```

編輯 `.env`，**全部都要改**：

- `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`：換成強密碼
- `JWT_SECRET`：用 `openssl rand -hex 32` 產生
- `ADMIN_PASSWORD`：換掉預設值，這個網站會暴露在公網
- `SITE_DOMAIN`：你的網域，例如 `xxx.duckdns.org`
- `BRIDGE_MODE=ros`

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

第一次建置 ROS 映像在 ARM 上需要十幾分鐘。完成後開 `https://<SITE_DOMAIN>`。

## 5. 日常操作

```bash
alias dc='docker compose -f docker-compose.yml -f docker-compose.prod.yml'
dc ps                        # 查看狀態
dc logs -f backend           # 後端日誌
git pull && dc up -d --build # 更新版本
dc stop simulator            # 測試失聯（FR-41）
```

## 注意事項

- **只有 Caddy 對外**：MySQL、後端、前端都不開埠，只能經由 `https://<SITE_DOMAIN>` 進入。
- **MySQL 密碼只在資料卷第一次建立時生效**；之後改 `.env` 不會改到資料庫（見 README 疑難排解）。
- **備份**：資料在 `mysql-data` 資料卷，需要時用 `dc exec mysql mysqldump -uroot -p usv > backup.sql`。
- Oracle 會回收長期閒置的 Always Free 執行個體；偶爾登入或確保 CPU 有使用量。
