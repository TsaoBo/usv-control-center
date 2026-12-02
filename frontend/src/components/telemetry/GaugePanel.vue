<script setup lang="ts">
import { computed } from 'vue'

import { STATE_LABELS, toKnots } from '@/composables/useFormat'
import { useVesselStore } from '@/stores/vessel'

// 其他 reason（start、stop 等）和狀態欄重複，不顯示
const REASON_LABELS: Record<string, string> = {
  low_battery: '低電量自動停止',
  heartbeat_timeout: '心跳逾時自動停止',
  mission_completed: '任務完成',
  mission_uploaded: '航線已上傳',
}

const vessel = useVesselStore()

const speed = computed(() => {
  const mps = vessel.telemetry?.speed_mps
  return mps === undefined ? '—' : `${mps.toFixed(2)} m/s（${toKnots(mps).toFixed(1)} 節）`
})
const heading = computed(() => {
  const deg = vessel.telemetry?.heading_deg
  return deg === undefined ? '—' : `${deg.toFixed(0)}°`
})
const gps = computed(() => {
  const t = vessel.telemetry
  return t ? `${t.lat.toFixed(6)}, ${t.lon.toFixed(6)}` : '—'
})
const battery = computed(() => {
  const pct = vessel.telemetry?.battery_pct
  return pct === undefined ? '—' : `${pct.toFixed(1)}%`
})
const batteryClass = computed(() => {
  const pct = vessel.telemetry?.battery_pct
  if (pct === undefined) return ''
  if (pct < 10) return 'critical'
  return pct < 20 ? 'warn' : ''
})
const state = computed(() => (vessel.status ? STATE_LABELS[vessel.status.state] : '—'))
const reason = computed(() => {
  const value = vessel.status?.reason
  return value ? REASON_LABELS[value] : undefined
})
// 航點序號資料從 0 開始，畫面與地圖標號從 1 開始
const waypoint = computed(() => {
  const seq = vessel.status?.current_waypoint
  return seq === null || seq === undefined || seq < 0 ? '—' : `第 ${seq + 1} 點`
})
</script>

<template>
  <section class="panel">
    <h2>
      儀表
      <span v-if="vessel.vesselLost" class="error-text">（資料已過期）</span>
    </h2>
    <dl :class="{ stale: vessel.vesselLost }">
      <dt>速度</dt>
      <dd data-test="speed">{{ speed }}</dd>
      <dt>航向</dt>
      <dd data-test="heading">{{ heading }}</dd>
      <dt>GPS</dt>
      <dd data-test="gps">{{ gps }}</dd>
      <dt>電量</dt>
      <dd data-test="battery" :class="batteryClass">{{ battery }}</dd>
      <dt>狀態</dt>
      <dd data-test="state">
        {{ state }}
        <span v-if="reason" class="muted">（{{ reason }}）</span>
      </dd>
      <dt>目前航點</dt>
      <dd data-test="waypoint">{{ waypoint }}</dd>
    </dl>
  </section>
</template>

<style scoped>
dl {
  display: grid;
  grid-template-columns: 80px 1fr;
  gap: 4px 8px;
  margin: 0;
}
dd {
  margin: 0;
  font-weight: bold;
}
.stale {
  opacity: 0.5;
}
.warn {
  color: #b7860b;
}
.critical {
  color: #c0392b;
}
</style>
