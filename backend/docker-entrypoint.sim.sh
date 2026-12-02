#!/bin/bash
# Northflank Service 2：同一個容器跑 Fast DDS Discovery Server 與模擬節點。
# Northflank 的 Pod 之間沒有 multicast，ROS 2 節點無法互相發現，
# 因此改用 discovery server（UDP 11811），後端那端也用 ROS_DISCOVERY_SERVER 指向這裡。
set -e
source /opt/ros/humble/setup.bash
source /ros2_ws/install/setup.bash

fast-discovery-server -i 0 -l 0.0.0.0 -p 11811 &
DISCOVERY_PID=$!
trap 'kill "$DISCOVERY_PID" 2>/dev/null' EXIT

# 模擬節點連本機的 discovery server
export ROS_DISCOVERY_SERVER="127.0.0.1:11811"
ros2 run usv_simulator simulator_node
