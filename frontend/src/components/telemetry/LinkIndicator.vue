<script setup lang="ts">
import { computed } from 'vue'

import { useVesselStore } from '@/stores/vessel'

const vessel = useVesselStore()

const backend = computed(() =>
  vessel.socketConnected ? { level: 'ok', text: '已連線' } : { level: 'down', text: '中斷' },
)
const ship = computed(() => {
  // 瀏覽器連不到後端時，無從得知後端與船之間的狀況
  if (!vessel.socketConnected) return { level: 'unknown', text: '未知' }
  if (vessel.vesselLost) return { level: 'down', text: '失聯' }
  return vessel.vesselConnected
    ? { level: 'ok', text: '已連線' }
    : { level: 'unknown', text: '等待中' }
})
</script>

<template>
  <div class="links">
    <span data-test="link-backend" :class="backend.level">
      <i aria-hidden="true" />瀏覽器↔後端：{{ backend.text }}
    </span>
    <span data-test="link-vessel" :class="ship.level">
      <i aria-hidden="true" />後端↔船：{{ ship.text }}
    </span>
  </div>
</template>

<style scoped>
.links {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
}
i {
  display: inline-block;
  width: 10px;
  height: 10px;
  margin-right: 4px;
  border-radius: 50%;
  background: #9aa7b5;
}
.ok i {
  background: #27ae60;
}
.down i {
  background: #d71920;
}
</style>
