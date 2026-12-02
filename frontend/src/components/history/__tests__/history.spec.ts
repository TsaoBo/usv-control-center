import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/history'
import { listMissions } from '@/api/missions'
import { buildChartOption } from '@/components/history/chartOption'
import HistoryQuery from '@/components/history/HistoryQuery.vue'
import HistoryRecords from '@/components/history/HistoryRecords.vue'
import PlaybackTimeline from '@/components/history/PlaybackTimeline.vue'
import { mission } from '@/components/mission/__tests__/fixtures'
import { sampleAt, useHistoryStore } from '@/stores/history'

vi.mock('@/api/history', () => ({
  getTelemetry: vi.fn(),
  getMissionCommands: vi.fn(),
  getMissionEvents: vi.fn(),
}))
vi.mock('@/api/missions', () => ({ listMissions: vi.fn() }))

const T0 = Date.parse('2026-12-01T03:00:00Z')
const point = (sec: number, patch: Partial<api.TelemetryPoint> = {}): api.TelemetryPoint => ({
  ts: new Date(T0 + sec * 1000).toISOString(),
  lat: 25 + sec / 1000,
  lon: 121,
  heading_deg: 0,
  speed_mps: 2,
  battery_pct: 80,
  ...patch,
})

describe('歷史查詢與回放', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(api.getTelemetry).mockResolvedValue([point(0), point(100)])
    vi.mocked(api.getMissionCommands).mockResolvedValue([
      {
        id: 1,
        ts: point(25).ts,
        command: 'STOP',
        accepted: true,
        message: '',
        latency_ms: 20,
      },
    ])
    vi.mocked(api.getMissionEvents).mockResolvedValue([
      { id: 1, ts: point(50).ts, type: 'LOW_BATTERY', level: 'WARN', message: '電量低' },
    ])
    vi.mocked(listMissions).mockResolvedValue([
      mission(),
      mission({ id: 9, name: '已完成', status: 'COMPLETED' }),
    ])
  })
  afterEach(() => vi.useRealTimers())

  it('區間查詢以 UTC ISO 8601 送出（FR-50）', async () => {
    const wrapper = mount(HistoryQuery)
    await wrapper.get('[data-test="from"]').setValue('2026-12-01T10:00')
    await wrapper.get('[data-test="to"]').setValue('2026-12-01T11:00')
    await wrapper.get('form').trigger('submit')
    expect(api.getTelemetry).toHaveBeenCalledWith({
      from: new Date('2026-12-01T10:00').toISOString(),
      to: new Date('2026-12-01T11:00').toISOString(),
    })
    expect(api.getMissionCommands).not.toHaveBeenCalled()
  })

  it('起訖時間顛倒時不查詢', async () => {
    const wrapper = mount(HistoryQuery)
    await wrapper.get('[data-test="from"]').setValue('2026-12-01T12:00')
    await wrapper.get('[data-test="to"]').setValue('2026-12-01T11:00')
    await wrapper.get('form').trigger('submit')
    expect(api.getTelemetry).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('起始時間必須早於結束時間')
  })

  it('只列出執行過的任務，點選後帶出軌跡與紀錄（FR-51、54）', async () => {
    const wrapper = mount(HistoryQuery)
    await flushPromises()
    const items = wrapper.findAll('[data-test="history-mission"]')
    expect(items).toHaveLength(1)
    await items[0]!.trigger('click')
    await flushPromises()
    expect(api.getTelemetry).toHaveBeenCalledWith({ mission_id: 9 })
    expect(useHistoryStore().samples).toHaveLength(2)
    const records = mount(HistoryRecords)
    expect(records.findAll('[data-test="command-record"]')).toHaveLength(1)
    expect(records.findAll('[data-test="event-record"]')).toHaveLength(1)
  })

  it('較舊的查詢回應不覆蓋較新的結果', async () => {
    const store = useHistoryStore()
    let resolveOld: (points: api.TelemetryPoint[]) => void = () => {}
    vi.mocked(api.getTelemetry)
      .mockReturnValueOnce(new Promise((resolve) => (resolveOld = resolve)))
      .mockResolvedValueOnce([point(0)])
    const old = store.queryRange('a', 'b')
    await store.queryRange('c', 'd')
    resolveOld([point(0), point(1)])
    await old
    expect(store.samples).toHaveLength(1)
  })

  it('在兩點間內插，航向走最短弧', () => {
    const samples = [
      { ...point(0, { heading_deg: 350 }), t: 0 },
      { ...point(10, { heading_deg: 10 }), t: 1000 },
    ]
    expect(sampleAt(samples, 500)?.lat).toBeCloseTo(25.005)
    expect(sampleAt(samples, 500)?.heading_deg).toBe(0)
    expect(sampleAt(samples, -1)?.t).toBe(0)
    expect(sampleAt([], 0)).toBeNull()
  })

  it.each([1, 2, 5, 10])('%sx 回放依倍速前進，可暫停（FR-53）', async (speed) => {
    const store = useHistoryStore()
    await store.queryMission(9)
    const wrapper = mount(PlaybackTimeline)
    await wrapper.get(`[data-speed="${speed}"]`).trigger('click')
    await wrapper.get('[data-test="play"]').trigger('click')
    vi.advanceTimersByTime(1000)
    expect(store.currentTime - T0).toBe(1000 * speed)
    await wrapper.get('[data-test="play"]').trigger('click')
    vi.advanceTimersByTime(1000)
    expect(store.currentTime - T0).toBe(1000 * speed)
  })

  it('可拖曳時間軸，播到結尾自動停止', async () => {
    const store = useHistoryStore()
    await store.queryMission(9)
    const wrapper = mount(PlaybackTimeline)
    await wrapper.get('input[type="range"]').setValue(String(T0 + 99000))
    expect(store.currentSample?.lat).toBeCloseTo(25.099)
    store.setSpeed(10)
    store.play()
    vi.advanceTimersByTime(500)
    expect(store.currentTime).toBe(T0 + 100000)
    expect(store.playing).toBe(false)
  })

  it('時間軸標出指令與告警位置（FR-54）', async () => {
    await useHistoryStore().queryMission(9)
    const markers = mount(PlaybackTimeline).findAll('.marker')
    expect(markers.map((m) => m.attributes('style'))).toEqual(['left: 25%;', 'left: 50%;'])
  })

  it('圖表含速度與電量，並標出目前時間點（FR-52）', () => {
    const option = buildChartOption([{ ...point(0), t: T0 }], T0 + 5)
    expect(option.series).toMatchObject([
      { name: '速度', data: [[T0, 2]], markLine: { data: [{ xAxis: T0 + 5 }] } },
      { name: '電量', data: [[T0, 80]], yAxisIndex: 1 },
    ])
  })
})
