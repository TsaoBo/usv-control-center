<script setup lang="ts">
import { computed } from 'vue'

import { useVesselStore } from '@/stores/vessel'

const vessel = useVesselStore()
const latest = computed(() => vessel.commandLog.find((e) => e.type === 'ESTOP'))
</script>

<template>
  <div class="estop">
    <span v-if="vessel.estopUnconfirmed" class="unconfirmed" role="alert">E-Stop 未確認</span>
    <span v-else-if="latest?.outcome === 'pending'" class="muted">E-Stop 送出中…</span>
    <span v-else-if="latest?.outcome === 'accepted'" class="muted">E-Stop 已確認</span>
    <!-- 刻意不綁定 disabled：任何情況都要能按（CLAUDE.md 規則 6） -->
    <button type="button" class="estop-button" @click="vessel.sendCommand('ESTOP')">
      緊急停止
    </button>
  </div>
</template>

<style scoped>
.estop {
  display: flex;
  align-items: center;
  gap: 10px;
}
.estop-button {
  padding: 10px 36px;
  border: 3px solid #7b0f0f;
  border-radius: 8px;
  background: #d71920;
  color: #fff;
  font-size: 20px;
  font-weight: bold;
}
.estop-button:active {
  background: #a30f15;
}
.unconfirmed {
  padding: 6px 10px;
  border-radius: 4px;
  background: #d71920;
  color: #fff;
  font-weight: bold;
}

/* 縮小留白讓 header 放得下，但仍是畫面上最大的按鈕 */
@media (max-width: 640px) {
  .estop {
    gap: 6px;
  }
  .estop-button {
    padding: 8px 20px;
    font-size: 18px;
  }
  .estop > span {
    font-size: 12px;
  }
}
</style>
