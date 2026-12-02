import type { StatusMessage, TelemetryMessage, VesselState } from '@/types'

export function telemetry(patch: Partial<TelemetryMessage> = {}): TelemetryMessage {
  return {
    type: 'telemetry',
    ts: '2026-12-01T03:00:00.200Z',
    lat: 25.16,
    lon: 121.78,
    heading_deg: 87.5,
    speed_mps: 2,
    battery_pct: 76.3,
    ...patch,
  }
}

export function status(state: VesselState, patch: Partial<StatusMessage> = {}): StatusMessage {
  return {
    type: 'status',
    state,
    mission_id: 12,
    current_waypoint: 0,
    is_loop: false,
    reason: '',
    ...patch,
  }
}
