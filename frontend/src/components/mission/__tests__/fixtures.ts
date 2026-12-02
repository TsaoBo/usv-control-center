import type { Mission } from '@/api/missions'

export function mission(patch: Partial<Mission> = {}): Mission {
  return {
    id: 7,
    name: '港口巡邏 A',
    is_loop: true,
    status: 'DRAFT',
    created_by: 1,
    cloned_from: null,
    created_at: '2026-12-01T00:00:00Z',
    started_at: null,
    ended_at: null,
    waypoints: [
      { seq: 1, lat: 25.2, lon: 121.8, speed_mps: 1.5, hold_sec: 10 },
      { seq: 0, lat: 25.1, lon: 121.7, speed_mps: 2, hold_sec: 0 },
    ],
    ...patch,
  }
}
