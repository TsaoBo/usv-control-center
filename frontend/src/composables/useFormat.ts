import type { CommandType, EventLevel, MissionStatus, VesselState } from '@/types'

export const STATE_LABELS: Record<VesselState, string> = {
  IDLE: '待命',
  RUNNING: '航行中',
  PAUSED: '暫停',
  ESTOP_LOCKED: 'E-Stop 鎖定',
}

export const COMMAND_LABELS: Record<CommandType, string> = {
  START: '啟動',
  STOP: '停止',
  RESUME: '續航',
  ESTOP: '緊急停止',
  RESET_ESTOP: '解除鎖定',
}

export const MISSION_STATUS_LABELS: Record<MissionStatus, string> = {
  DRAFT: '草稿',
  RUNNING: '執行中',
  PAUSED: '暫停',
  COMPLETED: '完成',
  ABORTED: '中止',
}

export const LEVEL_LABELS: Record<EventLevel, string> = {
  INFO: '通知',
  WARN: '警告',
  CRITICAL: '嚴重',
}

const KNOTS_PER_MPS = 1.943844

export function toKnots(mps: number): number {
  return mps * KNOTS_PER_MPS
}

/** 後端一律給 UTC，只在顯示時轉成當地時間。 */
export function formatDateTime(value: string | number | null): string {
  if (value === null) return '—'
  return new Date(value).toLocaleString('zh-TW', { hour12: false })
}
