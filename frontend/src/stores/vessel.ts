import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { StatusMessage, TelemetryMessage } from '@/types'

// 即時船況，只由 useTelemetrySocket 寫入（architecture.md 第 9 節）
// TODO：航跡尾巴（FR-13）、告警列表、允許指令表（architecture.md 第 5 節）
export const useVesselStore = defineStore('vessel', () => {
  const telemetry = ref<TelemetryMessage | null>(null)
  const status = ref<StatusMessage | null>(null)
  const vesselConnected = ref(false)
  const socketConnected = ref(false)
  return { telemetry, status, vesselConnected, socketConnected }
})
