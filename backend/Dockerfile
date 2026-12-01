# backend 與 simulator 共用此映像（usv-ros:dev）。build context 是專案根目錄。
FROM ros:humble

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-pip \
    && rm -rf /var/lib/apt/lists/*

# 1) 建置 ROS 2 workspace（自訂訊息 + 模擬節點）
#    --symlink-install：之後把 src 掛載進容器，改 Python 程式不必重建映像
WORKDIR /ros2_ws
COPY ros2_ws/src ./src
RUN . /opt/ros/humble/setup.sh && colcon build --symlink-install

# 2) 安裝後端 Python 套件
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip3 install --no-cache-dir -e ".[dev]"
COPY backend ./

COPY backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
