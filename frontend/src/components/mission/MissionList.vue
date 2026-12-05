<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import type { MissionSummary } from '@/api/missions'
import ConfirmDialog from '@/components/control/ConfirmDialog.vue'
import { MISSION_STATUS_LABELS } from '@/composables/useFormat'
import { useMissionStore } from '@/stores/mission'
import { useVesselStore } from '@/stores/vessel'

const REFRESH_DELAY_MS = 500

const mission = useMissionStore()
const vessel = useVesselStore()
const deleting = ref<MissionSummary | null>(null)

function confirmDelete(): void {
  if (deleting.value) void mission.remove(deleting.value.id)
  deleting.value = null
}

onMounted(() => mission.loadList())
// 船況改變時任務狀態也會跟著改（執行中、完成、中止）。
// 後端先推播再寫資料庫，稍等一下才讀得到新狀態。
let refreshTimer: ReturnType<typeof setTimeout> | undefined
watch(
  () => `${vessel.status?.state}:${vessel.status?.mission_id}`,
  () => {
    clearTimeout(refreshTimer)
    refreshTimer = setTimeout(() => mission.loadList(), REFRESH_DELAY_MS)
  },
)
onBeforeUnmount(() => clearTimeout(refreshTimer))
</script>

<template>
  <section class="panel">
    <h2>任務列表</h2>
    <div class="toolbar">
      <button type="button" data-test="new" @click="mission.newDraft()">新增任務</button>
      <button type="button" @click="mission.loadList()">重新整理</button>
    </div>
    <p v-if="!mission.missions.length" class="muted">尚無任務</p>
    <ul>
      <li
        v-for="item in mission.missions"
        :key="item.id"
        :class="{ selected: item.id === mission.currentId }"
        data-test="mission-item"
      >
        <span class="name">{{ item.name }}</span>
        <span class="muted">{{ MISSION_STATUS_LABELS[item.status] }}</span>
        <button type="button" data-test="load" @click="mission.load(item.id)">載入</button>
        <button type="button" data-test="clone" @click="mission.clone(item.id)">複製</button>
        <button
          type="button"
          data-test="delete"
          :disabled="item.status !== 'DRAFT'"
          @click="deleting = item"
        >
          刪除
        </button>
      </li>
    </ul>
    <ConfirmDialog
      v-if="deleting"
      title="刪除任務"
      :message="`確定要刪除「${deleting.name}」嗎？`"
      confirm-label="刪除"
      @confirm="confirmDelete"
      @cancel="deleting = null"
    />
  </section>
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
ul {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}
li {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 4px;
}
li.selected {
  background: #e3effa;
}
.name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
li button {
  padding: 1px 6px;
}
</style>
