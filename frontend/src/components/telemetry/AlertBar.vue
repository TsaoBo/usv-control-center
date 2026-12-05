<script setup lang="ts">
import { computed } from 'vue'

import { formatDateTime, LEVEL_LABELS } from '@/composables/useFormat'
import { useVesselStore } from '@/stores/vessel'

const LOW_BATTERY_PCT = 20
const CRITICAL_BATTERY_PCT = 10
const MAX_VISIBLE = 3

const vessel = useVesselStore()

// 依即時電量顯示，重新整理頁面後警告仍在
const batteryWarning = computed(() => {
  const pct = vessel.telemetry?.battery_pct
  if (pct === undefined || pct >= LOW_BATTERY_PCT) return null
  return pct < CRITICAL_BATTERY_PCT
    ? { level: 'CRITICAL', text: `電量低於 ${CRITICAL_BATTERY_PCT}%，船會自動停止` }
    : { level: 'WARN', text: `電量低於 ${LOW_BATTERY_PCT}%` }
})
</script>

<template>
  <div class="alerts" aria-live="polite">
    <div v-if="vessel.vesselLost" class="alert CRITICAL" data-test="lost">與船失聯</div>
    <div
      v-if="batteryWarning"
      class="alert"
      :class="batteryWarning.level"
      data-test="battery-warning"
    >
      {{ batteryWarning.text }}
    </div>
    <div
      v-for="alert in vessel.alerts.slice(0, MAX_VISIBLE)"
      :key="alert.id"
      class="alert"
      :class="alert.level"
      data-test="alert"
    >
      <span>{{ LEVEL_LABELS[alert.level] }}：{{ alert.message }}</span>
      <span class="time">{{ formatDateTime(alert.at) }}</span>
      <button type="button" aria-label="關閉通知" @click="vessel.dismissAlert(alert.id)">×</button>
    </div>
  </div>
</template>

<style scoped>
.alert {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 16px;
}
.alert button {
  padding: 0 8px;
}
.time {
  margin-left: auto;
  font-size: 12px;
}
@media (max-width: 640px) {
  .alert {
    flex-wrap: wrap;
    gap: 4px 8px;
    padding: 4px 12px;
  }
}
.INFO {
  background: #d9ebfa;
}
.WARN {
  background: #ffe58a;
}
.CRITICAL {
  background: #d71920;
  color: #fff;
  font-weight: bold;
}
</style>
