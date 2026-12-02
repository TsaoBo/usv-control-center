import { isAxiosError } from 'axios'
import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'

import { apiErrorMessage } from '@/api/client'
import { postCommand } from '@/api/commands'
import type {
  AlertMessage,
  CommandType,
  ServerMessage,
  StatusMessage,
  TelemetryMessage,
  VesselState,
} from '@/types'

/** 必須與 architecture.md 第 5 節的狀態表一致。 */
export const ALLOWED_COMMANDS: Record<VesselState, readonly CommandType[]> = {
  IDLE: ['START', 'ESTOP'],
  RUNNING: ['STOP', 'ESTOP'],
  PAUSED: ['RESUME', 'ESTOP'],
  ESTOP_LOCKED: ['RESET_ESTOP', 'ESTOP'],
}

export const TRAIL_WINDOW_MS = 5 * 60 * 1000
const MAX_ALERTS = 50
const MAX_COMMAND_LOG = 20

export interface TrailPoint {
  lat: number
  lon: number
  at: number // 瀏覽器收到的時間，避免受船端時鐘影響
}

export interface Alert extends AlertMessage {
  id: number
  at: number
}

export type CommandOutcome = 'pending' | 'accepted' | 'rejected' | 'timeout' | 'error'

export interface CommandLogEntry {
  id: number
  type: CommandType
  outcome: CommandOutcome
  message: string
  latency_ms: number | null
  at: number
}

function classifyFailure(error: unknown): { outcome: CommandOutcome; message: string } {
  if (isAxiosError(error)) {
    if (error.response?.status === 409) {
      return { outcome: 'rejected', message: apiErrorMessage(error) }
    }
    if (error.response?.status === 504 || error.code === 'ECONNABORTED') {
      return { outcome: 'timeout', message: apiErrorMessage(error, '船端逾時') }
    }
  }
  return { outcome: 'error', message: apiErrorMessage(error, '指令送出失敗') }
}

// telemetry／status／link 等即時資料只由 useTelemetrySocket 寫入（architecture.md 第 9 節）
export const useVesselStore = defineStore('vessel', () => {
  const telemetry = ref<TelemetryMessage | null>(null)
  const status = ref<StatusMessage | null>(null)
  const socketConnected = ref(false)
  const linkReported = ref<boolean | null>(null)
  const telemetryStale = ref(false)
  const trail = shallowRef<TrailPoint[]>([])
  const alerts = ref<Alert[]>([])
  const commandLog = ref<CommandLogEntry[]>([])
  const pendingCommand = ref<CommandType | null>(null)
  const estopUnconfirmed = ref(false)

  let nextId = 1
  let lastConfirmedEstop = 0

  const vesselLost = computed(() => telemetryStale.value || linkReported.value === false)
  const vesselConnected = computed(
    () => socketConnected.value && telemetry.value !== null && !vesselLost.value,
  )

  function applyMessage(message: ServerMessage): void {
    switch (message.type) {
      case 'telemetry': {
        telemetry.value = message
        telemetryStale.value = false
        const now = Date.now()
        const kept = trail.value.filter((p) => now - p.at <= TRAIL_WINDOW_MS)
        trail.value = [...kept, { lat: message.lat, lon: message.lon, at: now }]
        break
      }
      case 'status':
        status.value = message
        if (message.state === 'ESTOP_LOCKED') estopUnconfirmed.value = false
        break
      case 'link':
        linkReported.value = message.vessel_connected
        break
      case 'alert':
        alerts.value = [{ ...message, id: nextId++, at: Date.now() }, ...alerts.value].slice(
          0,
          MAX_ALERTS,
        )
        break
    }
  }

  function setSocketConnected(connected: boolean): void {
    socketConnected.value = connected
    // 斷線期間的 link 狀態不可信
    if (!connected) linkReported.value = null
  }

  function markTelemetryStale(): void {
    telemetryStale.value = true
  }

  function canSend(type: CommandType): boolean {
    // E-Stop 永遠不能被擋（CLAUDE.md 規則 6）
    if (type === 'ESTOP') return true
    const current = status.value
    if (!current || pendingCommand.value !== null) return false
    if (type === 'START' && current.mission_id === null) return false
    return ALLOWED_COMMANDS[current.state].includes(type)
  }

  function updateEntry(id: number, patch: Partial<CommandLogEntry>): void {
    commandLog.value = commandLog.value.map((e) => (e.id === id ? { ...e, ...patch } : e))
  }

  async function sendCommand(type: CommandType): Promise<void> {
    const id = nextId++
    const entry: CommandLogEntry = {
      id,
      type,
      outcome: 'pending',
      message: '',
      latency_ms: null,
      at: Date.now(),
    }
    commandLog.value = [entry, ...commandLog.value].slice(0, MAX_COMMAND_LOG)
    if (type !== 'ESTOP') pendingCommand.value = type

    let accepted = false
    try {
      const result = await postCommand(type)
      accepted = result.accepted
      updateEntry(id, {
        outcome: accepted ? 'accepted' : 'rejected',
        message: result.message,
        latency_ms: result.latency_ms,
      })
    } catch (error) {
      updateEntry(id, classifyFailure(error))
    } finally {
      if (type !== 'ESTOP') pendingCommand.value = null
    }

    if (type !== 'ESTOP') return
    if (accepted) {
      lastConfirmedEstop = Math.max(lastConfirmedEstop, id)
      estopUnconfirmed.value = false
      return
    }
    // 較早的請求晚回來、或船端即時狀態已是鎖定時，不需再示警
    const lockedNow = vesselConnected.value && status.value?.state === 'ESTOP_LOCKED'
    if (id > lastConfirmedEstop && !lockedNow) estopUnconfirmed.value = true
  }

  function dismissAlert(id: number): void {
    alerts.value = alerts.value.filter((a) => a.id !== id)
  }

  function reset(): void {
    telemetry.value = null
    status.value = null
    socketConnected.value = false
    linkReported.value = null
    telemetryStale.value = false
    trail.value = []
    alerts.value = []
    commandLog.value = []
    pendingCommand.value = null
    estopUnconfirmed.value = false
  }

  return {
    telemetry,
    status,
    socketConnected,
    linkReported,
    telemetryStale,
    vesselLost,
    vesselConnected,
    trail,
    alerts,
    commandLog,
    pendingCommand,
    estopUnconfirmed,
    applyMessage,
    setSocketConnected,
    markTelemetryStale,
    canSend,
    sendCommand,
    dismissAlert,
    reset,
  }
})
