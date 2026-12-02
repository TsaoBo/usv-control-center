import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'

import { apiErrorMessage } from '@/api/client'
import * as api from '@/api/history'
import { listMissions, type MissionSummary } from '@/api/missions'

export const PLAYBACK_SPEEDS = [1, 2, 5, 10] as const
export type PlaybackSpeed = (typeof PLAYBACK_SPEEDS)[number]

export interface TrackSample extends api.TelemetryPoint {
  t: number // epoch ms
}

function lerp(a: number, b: number, ratio: number): number {
  return a + (b - a) * ratio
}

/** 取得時間 t 的船位；降採樣後點距可能很大，所以在兩點間內插。 */
export function sampleAt(samples: TrackSample[], t: number): TrackSample | null {
  const first = samples[0]
  const last = samples[samples.length - 1]
  if (!first || !last) return null
  if (t <= first.t) return first
  if (t >= last.t) return last
  let low = 0
  let high = samples.length - 1
  while (high - low > 1) {
    const mid = (low + high) >> 1
    if (samples[mid]!.t <= t) low = mid
    else high = mid
  }
  const a = samples[low]!
  const b = samples[high]!
  const ratio = (t - a.t) / (b.t - a.t || 1)
  // 航向走最短的弧，避免 359° → 1° 時轉一整圈
  const turn = ((b.heading_deg - a.heading_deg + 540) % 360) - 180
  return {
    ...a,
    t,
    lat: lerp(a.lat, b.lat, ratio),
    lon: lerp(a.lon, b.lon, ratio),
    heading_deg: (a.heading_deg + turn * ratio + 360) % 360,
    speed_mps: lerp(a.speed_mps, b.speed_mps, ratio),
    battery_pct: lerp(a.battery_pct, b.battery_pct, ratio),
  }
}

export const useHistoryStore = defineStore('history', () => {
  const missions = ref<MissionSummary[]>([])
  const selectedMissionId = ref<number | null>(null)
  const samples = shallowRef<TrackSample[]>([])
  const commands = ref<api.CommandRecord[]>([])
  const events = ref<api.EventRecord[]>([])
  const loading = ref(false)
  const queried = ref(false)
  const error = ref('')
  const currentTime = ref(0)
  const playing = ref(false)
  const speed = ref<PlaybackSpeed>(1)
  // 快速切換查詢時，丟棄較舊的回應
  let requestSeq = 0

  const startTime = computed(() => samples.value[0]?.t ?? 0)
  const endTime = computed(() => samples.value[samples.value.length - 1]?.t ?? 0)
  const currentSample = computed(() => sampleAt(samples.value, currentTime.value))

  async function loadMissions(): Promise<void> {
    try {
      // 草稿尚未執行，沒有歷史資料
      missions.value = (await listMissions()).filter((m) => m.status !== 'DRAFT')
    } catch (e) {
      error.value = apiErrorMessage(e, '讀取任務列表失敗')
    }
  }

  async function query(
    missionId: number | null,
    fetcher: () => Promise<[api.TelemetryPoint[], api.CommandRecord[], api.EventRecord[]]>,
  ): Promise<void> {
    const seq = ++requestSeq
    selectedMissionId.value = missionId
    samples.value = []
    commands.value = []
    events.value = []
    currentTime.value = 0
    playing.value = false
    queried.value = false
    loading.value = true
    error.value = ''
    try {
      const [points, commandRecords, eventRecords] = await fetcher()
      if (seq !== requestSeq) return
      samples.value = points
        .map((p) => ({ ...p, lat: Number(p.lat), lon: Number(p.lon), t: Date.parse(p.ts) }))
        .sort((a, b) => a.t - b.t)
      commands.value = commandRecords
      events.value = eventRecords
      currentTime.value = startTime.value
      queried.value = true
    } catch (e) {
      if (seq === requestSeq) error.value = apiErrorMessage(e, '查詢失敗')
    } finally {
      if (seq === requestSeq) loading.value = false
    }
  }

  /** from／to 為 ISO 8601 UTC。 */
  function queryRange(from: string, to: string): Promise<void> {
    return query(null, async () => [await api.getTelemetry({ from, to }), [], []])
  }

  function queryMission(missionId: number): Promise<void> {
    return query(missionId, () =>
      Promise.all([
        api.getTelemetry({ mission_id: missionId }),
        api.getMissionCommands(missionId),
        api.getMissionEvents(missionId),
      ]),
    )
  }

  function seek(time: number): void {
    currentTime.value = Math.min(Math.max(time, startTime.value), endTime.value)
  }

  function play(): void {
    if (samples.value.length < 2) return
    if (currentTime.value >= endTime.value) currentTime.value = startTime.value
    playing.value = true
  }

  function pause(): void {
    playing.value = false
  }

  function setSpeed(value: PlaybackSpeed): void {
    speed.value = value
  }

  /** 由回放元件定時呼叫，elapsedMs 為實際經過時間。 */
  function tick(elapsedMs: number): void {
    if (!playing.value) return
    seek(currentTime.value + elapsedMs * speed.value)
    if (currentTime.value >= endTime.value) playing.value = false
  }

  return {
    missions,
    selectedMissionId,
    samples,
    commands,
    events,
    loading,
    queried,
    error,
    currentTime,
    playing,
    speed,
    startTime,
    endTime,
    currentSample,
    loadMissions,
    queryRange,
    queryMission,
    seek,
    play,
    pause,
    setSpeed,
    tick,
  }
})
