<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { formatDateTime, MISSION_STATUS_LABELS } from '@/composables/useFormat'
import { useHistoryStore } from '@/stores/history'

const history = useHistoryStore()

// datetime-local 使用當地時間，格式為 YYYY-MM-DDTHH:mm
function toLocalInput(date: Date): string {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
  return shifted.toISOString().slice(0, 16)
}

const from = ref(toLocalInput(new Date(Date.now() - 60 * 60 * 1000)))
// 欄位只到分鐘，結束時間進位才包含剛發生的資料
const to = ref(toLocalInput(new Date(Date.now() + 60 * 1000)))
const formError = ref('')

function submit(): void {
  const start = new Date(from.value)
  const end = new Date(to.value)
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    formError.value = '請輸入起訖時間'
  } else if (start >= end) {
    formError.value = '起始時間必須早於結束時間'
  } else {
    formError.value = ''
    void history.queryRange(start.toISOString(), end.toISOString())
  }
}

onMounted(() => history.loadMissions())
</script>

<template>
  <section class="panel">
    <h2>依時間區間查詢</h2>
    <form @submit.prevent="submit">
      <label>起 <input v-model="from" type="datetime-local" data-test="from" /></label>
      <label>訖 <input v-model="to" type="datetime-local" data-test="to" /></label>
      <button type="submit" :disabled="history.loading">查詢</button>
    </form>
    <p v-if="formError" class="error-text" role="alert">{{ formError }}</p>

    <h2 class="missions-title">依任務查詢</h2>
    <button type="button" @click="history.loadMissions()">重新整理</button>
    <p v-if="!history.missions.length" class="muted">尚無執行過的任務</p>
    <ul>
      <li v-for="item in history.missions" :key="item.id">
        <button
          type="button"
          data-test="history-mission"
          :class="{ selected: item.id === history.selectedMissionId }"
          @click="history.queryMission(item.id)"
        >
          <strong>{{ item.name }}</strong>
          <span>結果：{{ MISSION_STATUS_LABELS[item.status] }}</span>
          <span class="muted">起：{{ formatDateTime(item.started_at) }}</span>
          <span class="muted">訖：{{ formatDateTime(item.ended_at) }}</span>
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.missions-title {
  margin-top: 16px;
}
ul {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}
li button {
  display: flex;
  flex-direction: column;
  width: 100%;
  margin-bottom: 4px;
  text-align: left;
}
li button.selected {
  background: #e3effa;
}
</style>
