import type { MissionStatus } from '@/types'

import { http } from './client'

// architecture.md 8.1 沒有定義任務的 JSON 欄位，以下對應 backend/app/schemas/missions.py
export interface WaypointInput {
  lat: number
  lon: number
  speed_mps: number
  hold_sec: number
}

export interface MissionWaypoint extends WaypointInput {
  seq: number // 從 0 開始
}

export interface MissionSummary {
  id: number
  name: string
  is_loop: boolean
  status: MissionStatus
  created_by: number
  cloned_from: number | null
  created_at: string
  started_at: string | null
  ended_at: string | null
}

export interface Mission extends MissionSummary {
  waypoints: MissionWaypoint[]
}

export interface MissionInput {
  name: string
  is_loop: boolean
  waypoints: WaypointInput[] // 陣列順序就是航行順序
}

export interface MissionPage {
  items: MissionSummary[]
  total: number
  limit: number
  offset: number
}

const PAGE_SIZE = 200

/** 讀完所有分頁；後端依 id 由新到舊排列。 */
export async function listMissions(): Promise<MissionSummary[]> {
  const missions: MissionSummary[] = []
  let total = 0
  do {
    const { data } = await http.get<MissionPage>('/missions', {
      params: { limit: PAGE_SIZE, offset: missions.length },
    })
    if (!data.items.length) break
    missions.push(...data.items)
    total = data.total
  } while (missions.length < total)
  return missions
}

export async function getMission(id: number): Promise<Mission> {
  const { data } = await http.get<Mission>(`/missions/${id}`)
  return data
}

export async function createMission(input: MissionInput): Promise<Mission> {
  const { data } = await http.post<Mission>('/missions', input)
  return data
}

export async function updateMission(id: number, input: MissionInput): Promise<Mission> {
  const { data } = await http.put<Mission>(`/missions/${id}`, input)
  return data
}

export async function deleteMission(id: number): Promise<void> {
  await http.delete(`/missions/${id}`)
}

export async function cloneMission(id: number): Promise<Mission> {
  const { data } = await http.post<Mission>(`/missions/${id}/clone`)
  return data
}

export async function uploadMission(id: number): Promise<void> {
  await http.post(`/missions/${id}/upload`)
}
