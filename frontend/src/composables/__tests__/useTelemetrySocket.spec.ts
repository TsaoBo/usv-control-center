import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, type EffectScope } from 'vue'

import { useTelemetrySocket } from '@/composables/useTelemetrySocket'
import { telemetry } from '@/stores/__tests__/fixtures'
import { useAuthStore } from '@/stores/auth'
import { useVesselStore } from '@/stores/vessel'

class FakeSocket {
  static instances: FakeSocket[] = []
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: ((event: { code: number }) => void) | null = null
  sent: string[] = []
  closed = false
  constructor(public url: string) {
    FakeSocket.instances.push(this)
  }
  send(data: string): void {
    this.sent.push(data)
  }
  close(): void {
    this.closed = true
  }
}

const latest = () => FakeSocket.instances[FakeSocket.instances.length - 1]!

describe('useTelemetrySocket', () => {
  let scope: EffectScope

  beforeEach(() => {
    vi.useFakeTimers()
    FakeSocket.instances = []
    vi.stubGlobal('WebSocket', FakeSocket)
    setActivePinia(createPinia())
    useAuthStore().token = 'a b'
    scope = effectScope()
    scope.run(() => useTelemetrySocket())
  })
  afterEach(() => {
    scope.stop()
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('帶 token 連到 /ws，收到訊息更新 store', () => {
    expect(latest().url).toMatch(/^ws:\/\/[^/]+\/ws\?token=a%20b$/)
    latest().onopen!()
    latest().onmessage!({ data: JSON.stringify(telemetry({ speed_mps: 1.5 })) })
    latest().onmessage!({ data: 'not json' })
    expect(useVesselStore().telemetry?.speed_mps).toBe(1.5)
    expect(useVesselStore().socketConnected).toBe(true)
  })

  it('超過 3 秒沒有遙測就標記失聯，收到後恢復（FR-41）', () => {
    const vessel = useVesselStore()
    latest().onopen!()
    latest().onmessage!({ data: JSON.stringify(telemetry()) })
    vi.advanceTimersByTime(2999)
    expect(vessel.vesselLost).toBe(false)
    vi.advanceTimersByTime(1)
    expect(vessel.vesselLost).toBe(true)
    latest().onmessage!({ data: JSON.stringify(telemetry()) })
    expect(vessel.vesselLost).toBe(false)
  })

  it('每 10 秒送一次 ping', () => {
    latest().onopen!()
    vi.advanceTimersByTime(20000)
    expect(latest().sent).toEqual(['{"type":"ping"}', '{"type":"ping"}'])
  })

  it('斷線後以 1、2、4、8、10、10 秒重連', () => {
    for (const delay of [1000, 2000, 4000, 8000, 10000, 10000]) {
      const count = FakeSocket.instances.length
      latest().onclose!({ code: 1006 })
      vi.advanceTimersByTime(delay - 1)
      expect(FakeSocket.instances).toHaveLength(count)
      vi.advanceTimersByTime(1)
      expect(FakeSocket.instances).toHaveLength(count + 1)
    }
  })

  it('token 被拒絕時登出且不重連（FR-02）', async () => {
    latest().onclose!({ code: 1008 })
    await nextTick()
    vi.advanceTimersByTime(60000)
    expect(useAuthStore().isLoggedIn).toBe(false)
    expect(FakeSocket.instances).toHaveLength(1)
  })

  it('登出時關閉連線', async () => {
    const socket = latest()
    useAuthStore().logout()
    await nextTick()
    expect(socket.closed).toBe(true)
    expect(socket.onclose).toBeNull()
  })
})
