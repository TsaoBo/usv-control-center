<script setup lang="ts">
import { ref, watch } from 'vue'

import { COMMAND_LABELS } from '@/composables/useFormat'
import { useVesselStore, type CommandOutcome } from '@/stores/vessel'
import type { CommandType } from '@/types'

import ConfirmDialog from './ConfirmDialog.vue'

// E-Stop 固定在頁首（EStopButton），不放在這裡
const BUTTONS: readonly CommandType[] = ['START', 'STOP', 'RESUME', 'RESET_ESTOP']
const OUTCOME_LABELS: Record<CommandOutcome, string> = {
  pending: '送出中…',
  accepted: '成功',
  rejected: '拒絕',
  timeout: '逾時',
  error: '失敗',
}

const vessel = useVesselStore()
const confirmingReset = ref(false)

function press(type: CommandType): void {
  if (type === 'RESET_ESTOP') confirmingReset.value = true
  else void vessel.sendCommand(type)
}

function confirmReset(): void {
  confirmingReset.value = false
  void vessel.sendCommand('RESET_ESTOP')
}

// 對話框開著時船況改變（例如已由他處解除），就收回確認
watch(
  () => vessel.status?.state,
  (state) => {
    if (state !== 'ESTOP_LOCKED') confirmingReset.value = false
  },
)
</script>

<template>
  <section class="panel">
    <h2>控制指令</h2>
    <div class="buttons">
      <button
        v-for="type in BUTTONS"
        :key="type"
        type="button"
        :data-command="type"
        :disabled="!vessel.canSend(type)"
        @click="press(type)"
      >
        {{ COMMAND_LABELS[type] }}
      </button>
    </div>
    <ul v-if="vessel.commandLog.length" class="log" aria-live="polite">
      <li v-for="entry in vessel.commandLog.slice(0, 5)" :key="entry.id" :class="entry.outcome">
        {{ COMMAND_LABELS[entry.type] }}：{{ OUTCOME_LABELS[entry.outcome] }}
        <span v-if="entry.message">— {{ entry.message }}</span>
        <span v-if="entry.latency_ms !== null" class="muted">（{{ entry.latency_ms }} ms）</span>
      </li>
    </ul>
    <ConfirmDialog
      v-if="confirmingReset"
      title="解除 E-Stop 鎖定"
      message="請先確認現場狀況安全。解除後船會回到待命。"
      confirm-label="確認解除"
      @confirm="confirmReset"
      @cancel="confirmingReset = false"
    />
  </section>
</template>

<style scoped>
.buttons {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
}
.buttons button {
  padding: 8px 4px;
}
@media (max-width: 400px) {
  .buttons {
    grid-template-columns: repeat(2, 1fr);
  }
}
.log {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}
.log .accepted {
  color: #1e7e45;
}
.log .rejected,
.log .timeout,
.log .error {
  color: #c0392b;
}
</style>
