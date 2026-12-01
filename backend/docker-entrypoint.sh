#!/bin/bash
# 載入 ROS 2 環境後再執行指令，讓 rclpy 與 usv_interfaces 可以被 import。
set -e
source /opt/ros/humble/setup.bash
source /ros2_ws/install/setup.bash
exec "$@"
