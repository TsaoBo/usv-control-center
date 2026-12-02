import { AxiosError, type AxiosResponse } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { postCommand } from '@/api/commands'
import { ALLOWED_COMMANDS, TRAIL_WINDOW_MS, useVesselStore } from '@/stores/vessel'
import type { CommandResult, CommandType, VesselState } from '@/types'

import { status, telemetry } from './fixtures'

vi.mock('@/api/commands', () => ({ postCommand: vi.fn() }))

const ALL: CommandType[] = ['START', 'STOP', 'RESUME', 'ESTOP', 'RESET_ESTOP']
const ok: CommandResult = { accepted: true, message: 'ok', state: 'IDLE', latency_ms: 12 }

function httpError(code: number, message: string): AxiosError {
  const response = { status: code, data: { error: { code: 'X', message } } } as AxiosResponse
  return new AxiosError('failed', 'ERR_BAD_RESPONSE', undefined, undefined, response)
}

describe('vessel store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(postCommand).mockReset().mockResolvedValue(ok)
  })
  afterEach(() => vi.useRealTimers())

  it('允許指令表與 architecture.md 第 5 節一致', () => {
    expect(ALLOWED_COMMANDS).toEqual({
      IDLE: ['START', 'ESTOP'],
      RUNNING: ['STOP', 'ESTOP'],
      PAUSED: ['RESUME', 'ESTOP'],
      ESTOP_LOCKED: ['RESET_ESTOP', 'ESTOP'],
    })
  })

  it.each<VesselState>(['IDLE', 'RUNNING', 'PAUSED', 'ESTOP_LOCKED'])(
    '%s 狀態只開放表列指令',
    (state) => {
      const vessel = useVesselStore()
      vessel.applyMessage(status(state))
      expect(ALL.filter((c) => vessel.canSend(c)).sort()).toEqual(
        [...ALLOWED_COMMANDS[state]].sort(),
      )
    },
  )

  it('尚未收到狀態時只有 E-Stop 可送', () => {
    const vessel = useVesselStore()
    expect(ALL.filter((c) => vessel.canSend(c))).toEqual(['ESTOP'])
  })

  it('沒有上傳航線時不可啟動', () => {
    const vessel = useVesselStore()
    vessel.applyMessage(status('IDLE', { mission_id: null }))
    expect(vessel.canSend('START')).toBe(false)
  })

  it('其他指令處理中時，E-Stop 仍可送出且會實際送出', async () => {
    const vessel = useVesselStore()
    vessel.applyMessage(status('RUNNING'))
    vi.mocked(postCommand).mockReturnValue(new Promise(() => {}))
    void vessel.sendCommand('STOP')
    expect(vessel.canSend('STOP')).toBe(false)
    expect(vessel.canSend('ESTOP')).toBe(true)
    void vessel.sendCommand('ESTOP')
    void vessel.sendCommand('ESTOP')
    expect(vi.mocked(postCommand).mock.calls).toEqual([['STOP'], ['ESTOP'], ['ESTOP']])
  })

  it('記錄成功與船端拒絕的結果', async () => {
    const vessel = useVesselStore()
    await vessel.sendCommand('START')
    expect(vessel.commandLog[0]).toMatchObject({ outcome: 'accepted', latency_ms: 12 })

    vi.mocked(postCommand).mockResolvedValue({ ...ok, accepted: false, message: '鎖定中' })
    await vessel.sendCommand('START')
    expect(vessel.commandLog[0]).toMatchObject({ outcome: 'rejected', message: '鎖定中' })
  })

  it.each([
    [httpError(409, '鎖定中，無法啟動'), 'rejected', '鎖定中，無法啟動'],
    [httpError(504, '船端沒有回應'), 'timeout', '船端沒有回應'],
    [new AxiosError('timeout', 'ECONNABORTED'), 'timeout', '無法連線到後端'],
    [new AxiosError('down', 'ERR_NETWORK'), 'error', '無法連線到後端'],
  ])('依錯誤分類指令結果', async (error, outcome, message) => {
    const vessel = useVesselStore()
    vi.mocked(postCommand).mockRejectedValue(error)
    await vessel.sendCommand('START')
    expect(vessel.commandLog[0]).toMatchObject({ outcome, message })
    expect(vessel.pendingCommand).toBeNull()
  })

  it('E-Stop 失敗時示警，之後船端回報鎖定就解除', async () => {
    const vessel = useVesselStore()
    vi.mocked(postCommand).mockRejectedValue(httpError(504, '逾時'))
    await vessel.sendCommand('ESTOP')
    expect(vessel.estopUnconfirmed).toBe(true)
    vessel.applyMessage(status('ESTOP_LOCKED'))
    expect(vessel.estopUnconfirmed).toBe(false)
  })

  it('較早的 E-Stop 晚回來失敗時，不覆蓋較新的成功結果', async () => {
    const vessel = useVesselStore()
    let fail: (reason: Error) => void = () => {}
    vi.mocked(postCommand)
      .mockReturnValueOnce(new Promise((_, reject) => (fail = reject)))
      .mockResolvedValueOnce(ok)
    const first = vessel.sendCommand('ESTOP')
    await vessel.sendCommand('ESTOP')
    fail(new Error('late'))
    await first
    expect(vessel.estopUnconfirmed).toBe(false)
  })

  it('航跡只保留最近 5 分鐘（FR-13）', () => {
    vi.useFakeTimers()
    const vessel = useVesselStore()
    vessel.applyMessage(telemetry({ lat: 1 }))
    vi.advanceTimersByTime(TRAIL_WINDOW_MS - 1000)
    vessel.applyMessage(telemetry({ lat: 2 }))
    expect(vessel.trail.map((p) => p.lat)).toEqual([1, 2])
    vi.advanceTimersByTime(2000)
    vessel.applyMessage(telemetry({ lat: 3 }))
    expect(vessel.trail.map((p) => p.lat)).toEqual([2, 3])
  })

  it('依 link 訊息與遙測新鮮度判斷船的連線', () => {
    const vessel = useVesselStore()
    vessel.setSocketConnected(true)
    vessel.applyMessage(telemetry())
    expect(vessel.vesselConnected).toBe(true)
    vessel.applyMessage({ type: 'link', vessel_connected: false })
    expect(vessel.vesselLost).toBe(true)
    vessel.setSocketConnected(false)
    expect(vessel.linkReported).toBeNull()
  })
})
