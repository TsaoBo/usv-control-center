# 船的狀態，狀態改變時與每 1 秒發送（architecture.md 5、6.2）
uint8 IDLE=0
uint8 RUNNING=1
uint8 PAUSED=2
uint8 ESTOP_LOCKED=3
builtin_interfaces/Time stamp
uint8 state
int32 mission_id         # -1 表示沒有任務
int32 current_waypoint   # 正在前往的航點序號，-1 表示沒有
bool is_loop
string reason            # 最近一次狀態改變的原因，例如 "low_battery"
