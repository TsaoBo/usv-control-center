import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { apiErrorMessage } from '@/api/client'
import * as api from '@/api/missions'
import type { MissionStatus } from '@/types'

export const SPEED_RANGE = { min: 0.1, max: 3.0, default: 2.0 } as const
export const HOLD_RANGE = { min: 0, max: 600, default: 0 } as const
export const NAME_MAX_LENGTH = 100

export interface EditableWaypoint {
  key: number // v-for 用，排序後仍能對應同一列
  lat: number
  lon: number
  speed_mps: number
  hold_sec: number
}

function within(value: number, range: { min: number; max: number }): boolean {
  return Number.isFinite(value) && value >= range.min && value <= range.max
}

// 對應 DB 的 DECIMAL(10,7)，避免存檔後重新載入的值不同
function roundCoordinate(value: number): number {
  return Math.round(value * 1e7) / 1e7
}

export const useMissionStore = defineStore('mission', () => {
  const missions = ref<api.MissionSummary[]>([])
  const currentId = ref<number | null>(null)
  const name = ref('')
  const isLoop = ref(false)
  const status = ref<MissionStatus | null>(null) // null 表示尚未存檔
  const waypoints = ref<EditableWaypoint[]>([])
  const dirty = ref(false)
  const busy = ref(false)
  const error = ref('')
  const notice = ref('')
  let nextKey = 1

  const editable = computed(() => status.value === null || status.value === 'DRAFT')

  const validationError = computed(() => {
    if (!name.value.trim()) return '請輸入任務名稱'
    if (waypoints.value.length === 0) return '請在地圖上點擊新增航點'
    for (const [index, wp] of waypoints.value.entries()) {
      if (!within(wp.speed_mps, SPEED_RANGE)) {
        return `航點 ${index + 1} 的速度需介於 ${SPEED_RANGE.min}–${SPEED_RANGE.max} m/s`
      }
      if (!within(wp.hold_sec, HOLD_RANGE)) {
        return `航點 ${index + 1} 的停留時間需介於 ${HOLD_RANGE.min}–${HOLD_RANGE.max} 秒`
      }
    }
    return ''
  })

  function touch(): void {
    dirty.value = true
    notice.value = ''
  }

  function addWaypoint(lat: number, lon: number): void {
    if (!editable.value) return
    waypoints.value.push({
      key: nextKey++,
      lat: roundCoordinate(lat),
      lon: roundCoordinate(lon),
      speed_mps: SPEED_RANGE.default,
      hold_sec: HOLD_RANGE.default,
    })
    touch()
  }

  function updateWaypoint(index: number, patch: Partial<Omit<EditableWaypoint, 'key'>>): void {
    const wp = waypoints.value[index]
    if (!editable.value || !wp) return
    const next = { ...wp, ...patch }
    next.lat = roundCoordinate(next.lat)
    next.lon = roundCoordinate(next.lon)
    waypoints.value[index] = next
    touch()
  }

  function removeWaypoint(index: number): void {
    if (!editable.value || !waypoints.value[index]) return
    waypoints.value.splice(index, 1)
    touch()
  }

  function moveWaypoint(index: number, offset: -1 | 1): void {
    const target = index + offset
    const a = waypoints.value[index]
    const b = waypoints.value[target]
    if (!editable.value || !a || !b) return
    waypoints.value[index] = b
    waypoints.value[target] = a
    touch()
  }

  function setName(value: string): void {
    if (!editable.value) return
    name.value = value
    touch()
  }

  function setLoop(value: boolean): void {
    if (!editable.value) return
    isLoop.value = value
    touch()
  }

  function newDraft(): void {
    currentId.value = null
    name.value = ''
    isLoop.value = false
    status.value = null
    waypoints.value = []
    dirty.value = false
    error.value = ''
    notice.value = ''
  }

  function applyMission(mission: api.Mission): void {
    currentId.value = mission.id
    name.value = mission.name
    isLoop.value = mission.is_loop
    status.value = mission.status
    waypoints.value = [...mission.waypoints]
      .sort((a, b) => a.seq - b.seq)
      .map((wp) => ({
        key: nextKey++,
        lat: Number(wp.lat),
        lon: Number(wp.lon),
        speed_mps: wp.speed_mps,
        hold_sec: wp.hold_sec,
      }))
    dirty.value = false
  }

  async function run(action: () => Promise<void>): Promise<boolean> {
    busy.value = true
    error.value = ''
    notice.value = ''
    try {
      await action()
      return true
    } catch (e) {
      error.value = apiErrorMessage(e)
      return false
    } finally {
      busy.value = false
    }
  }

  async function refreshList(): Promise<void> {
    missions.value = await api.listMissions()
    // 任務開始或結束後，編輯器裡的狀態要跟著鎖定
    const current = missions.value.find((m) => m.id === currentId.value)
    if (current) status.value = current.status
  }

  // 背景更新不經過 run()，以免清掉剛顯示的操作結果訊息
  async function loadList(): Promise<void> {
    try {
      await refreshList()
    } catch (e) {
      error.value = apiErrorMessage(e, '讀取任務列表失敗')
    }
  }

  const load = (id: number) => run(async () => applyMission(await api.getMission(id)))

  async function save(): Promise<boolean> {
    if (!editable.value || validationError.value) return false
    const input: api.MissionInput = {
      name: name.value.trim(),
      is_loop: isLoop.value,
      waypoints: waypoints.value.map(({ lat, lon, speed_mps, hold_sec }) => ({
        lat,
        lon,
        speed_mps,
        hold_sec,
      })),
    }
    return run(async () => {
      const saved =
        currentId.value === null
          ? await api.createMission(input)
          : await api.updateMission(currentId.value, input)
      applyMission(saved)
      await refreshList()
      notice.value = '已存檔'
    })
  }

  const remove = (id: number) =>
    run(async () => {
      await api.deleteMission(id)
      if (currentId.value === id) newDraft()
      await refreshList()
    })

  const clone = (id: number) =>
    run(async () => {
      applyMission(await api.cloneMission(id))
      await refreshList()
      notice.value = '已複製成新草稿'
    })

  async function upload(): Promise<boolean> {
    const id = currentId.value
    // 上傳的是後端已存的版本，有未存的修改時不可上傳
    if (id === null || dirty.value || status.value !== 'DRAFT') return false
    return run(async () => {
      await api.uploadMission(id)
      notice.value = '航線已上傳到船上'
    })
  }

  return {
    missions,
    currentId,
    name,
    isLoop,
    status,
    waypoints,
    dirty,
    busy,
    error,
    notice,
    editable,
    validationError,
    addWaypoint,
    updateWaypoint,
    removeWaypoint,
    moveWaypoint,
    setName,
    setLoop,
    newDraft,
    loadList,
    load,
    save,
    remove,
    clone,
    upload,
  }
})
