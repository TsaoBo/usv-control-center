import type { CommandType, EventLevel, EventType } from '@/types'

import { http } from './client'

// architecture.md 8.1 沒有定義回應欄位，以下對應 backend/app/schemas/ 的 history.py、missions.py
export interface TelemetryPoint {
  ts: string
  lat: number
  lon: number
  heading_deg: number
  speed_mps: number
  battery_pct: number
}

export interface CommandRecord {
  id: number
  ts: string
  command: CommandType
  accepted: boolean
  message: string
  latency_ms: number
}

export interface EventRecord {
  id: number
  ts: string
  type: EventType
  level: EventLevel
  message: string
}

export interface TelemetryHistory {
  points: TelemetryPoint[]
  total: number // 降採樣前的筆數
  downsampled: boolean
}

export type TelemetryQuery = { from: string; to: string } | { mission_id: number }

export async function getTelemetry(query: TelemetryQuery): Promise<TelemetryPoint[]> {
  // 24 小時的降採樣查詢可能比一般請求慢
  const { data } = await http.get<TelemetryHistory>('/history/telemetry', {
    params: query,
    timeout: 30000,
  })
  return data.points
}

export async function getMissionCommands(missionId: number): Promise<CommandRecord[]> {
  const { data } = await http.get<CommandRecord[]>(`/missions/${missionId}/commands`)
  return data
}

export async function getMissionEvents(missionId: number): Promise<EventRecord[]> {
  const { data } = await http.get<EventRecord[]>('/events', {
    params: { mission_id: missionId },
  })
  return data
}
