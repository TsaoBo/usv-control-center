/**
 * 前後端共用的資料型別。
 * ★ 共用契約：必須與 backend/app/schemas/（enums.py、ws.py、commands.py）一致，
 *   改動時要一起改（CLAUDE.md 規則 8）。
 */

export type VesselState = 'IDLE' | 'RUNNING' | 'PAUSED' | 'ESTOP_LOCKED'
export type CommandType = 'START' | 'STOP' | 'RESUME' | 'ESTOP' | 'RESET_ESTOP'
export type MissionStatus = 'DRAFT' | 'RUNNING' | 'PAUSED' | 'COMPLETED' | 'ABORTED'
export type EventType =
  'LOW_BATTERY' | 'BATTERY_CRITICAL' | 'LINK_LOST' | 'LINK_RESTORED' | 'AUTO_STOP'
export type EventLevel = 'INFO' | 'WARN' | 'CRITICAL'

// ---- WebSocket 伺服器推送（architecture.md 8.2）----
export interface TelemetryMessage {
  type: 'telemetry'
  ts: string // ISO 8601 UTC
  lat: number
  lon: number
  heading_deg: number
  speed_mps: number
  battery_pct: number
}

export interface StatusMessage {
  type: 'status'
  state: VesselState
  mission_id: number | null
  current_waypoint: number | null
  is_loop: boolean
  reason: string
}

export interface AlertMessage {
  type: 'alert'
  event: EventType
  level: EventLevel
  message: string
}

export interface LinkMessage {
  type: 'link'
  vessel_connected: boolean
}

export type ServerMessage = TelemetryMessage | StatusMessage | AlertMessage | LinkMessage

// ---- 指令（POST /api/commands）----
export interface CommandRequest {
  type: CommandType
}

export interface CommandResult {
  accepted: boolean
  message: string
  state: VesselState | null
  latency_ms: number
}

// ---- 錯誤格式 ----
export interface ErrorResponse {
  error: { code: string; message: string }
}
