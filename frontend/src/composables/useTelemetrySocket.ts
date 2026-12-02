import { onScopeDispose, watch } from 'vue'

import { useAuthStore } from '@/stores/auth'
import { useVesselStore } from '@/stores/vessel'
import type { ServerMessage } from '@/types'

export const LOST_TIMEOUT_MS = 3000
export const PING_INTERVAL_MS = 10000
export const MAX_RECONNECT_MS = 10000
// 後端驗證失敗時使用的 close code
const POLICY_VIOLATION = 1008

const MESSAGE_TYPES: readonly string[] = ['telemetry', 'status', 'alert', 'link']

function parseMessage(raw: unknown): ServerMessage | null {
  if (typeof raw !== 'string') return null
  try {
    const data: unknown = JSON.parse(raw)
    if (typeof data !== 'object' || data === null || !('type' in data)) return null
    return MESSAGE_TYPES.includes(String(data.type)) ? (data as ServerMessage) : null
  } catch {
    return null
  }
}

/**
 * WebSocket 連線（/ws?token=），是 vessel store 即時資料的唯一寫入者。
 * 登入時連線、登出時中斷；斷線以指數退避重連；超過 3 秒沒有遙測就標記失聯（FR-41）。
 */
export function useTelemetrySocket(): void {
  const auth = useAuthStore()
  const vessel = useVesselStore()

  let socket: WebSocket | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | undefined
  let pingTimer: ReturnType<typeof setInterval> | undefined
  let watchdog: ReturnType<typeof setTimeout> | undefined
  let attempts = 0

  function armWatchdog(): void {
    clearTimeout(watchdog)
    watchdog = setTimeout(() => vessel.markTelemetryStale(), LOST_TIMEOUT_MS)
  }

  function connect(token: string): void {
    const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(
      `${scheme}://${window.location.host}/ws?token=${encodeURIComponent(token)}`,
    )
    socket = ws
    ws.onopen = () => {
      attempts = 0
      vessel.setSocketConnected(true)
      pingTimer = setInterval(() => ws.send(JSON.stringify({ type: 'ping' })), PING_INTERVAL_MS)
    }
    ws.onmessage = (event: MessageEvent) => {
      const message = parseMessage(event.data)
      if (!message) return
      if (message.type === 'telemetry') armWatchdog()
      vessel.applyMessage(message)
    }
    ws.onclose = (event: CloseEvent) => {
      clearInterval(pingTimer)
      vessel.setSocketConnected(false)
      if (event.code === POLICY_VIOLATION) {
        auth.logout()
        return
      }
      const delay = Math.min(1000 * 2 ** attempts, MAX_RECONNECT_MS)
      attempts += 1
      reconnectTimer = setTimeout(() => connect(token), delay)
    }
  }

  function disconnect(): void {
    clearTimeout(reconnectTimer)
    clearTimeout(watchdog)
    clearInterval(pingTimer)
    attempts = 0
    if (socket) {
      // 主動關閉時不可觸發重連
      socket.onopen = socket.onmessage = socket.onclose = null
      socket.close()
      socket = null
      vessel.setSocketConnected(false)
    }
  }

  watch(
    () => auth.token,
    (token) => {
      disconnect()
      if (!token) return
      armWatchdog()
      connect(token)
    },
    { immediate: true },
  )

  onScopeDispose(disconnect)
}
