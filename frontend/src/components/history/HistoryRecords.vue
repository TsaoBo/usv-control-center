<script setup lang="ts">
import { COMMAND_LABELS, formatDateTime, LEVEL_LABELS } from '@/composables/useFormat'
import { useHistoryStore } from '@/stores/history'

const history = useHistoryStore()
</script>

<template>
  <section class="panel">
    <h2>指令紀錄</h2>
    <p v-if="!history.commands.length" class="muted">無</p>
    <div v-else class="table-scroll">
      <table>
        <thead>
          <tr>
            <th>時間</th>
            <th>指令</th>
            <th>結果</th>
            <th>延遲</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in history.commands" :key="c.id" data-test="command-record">
            <td>{{ formatDateTime(c.ts) }}</td>
            <td>{{ COMMAND_LABELS[c.command] }}</td>
            <td :title="c.message">{{ c.accepted ? '成功' : `拒絕：${c.message}` }}</td>
            <td>{{ c.latency_ms }} ms</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h2>告警事件</h2>
    <p v-if="!history.events.length" class="muted">無</p>
    <div v-else class="table-scroll">
      <table>
        <thead>
          <tr>
            <th>時間</th>
            <th>等級</th>
            <th>訊息</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="e in history.events" :key="e.id" data-test="event-record">
            <td>{{ formatDateTime(e.ts) }}</td>
            <td>{{ LEVEL_LABELS[e.level] }}</td>
            <td>{{ e.message }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
table {
  width: 100%;
  margin-bottom: 12px;
  border-collapse: collapse;
  font-size: 12px;
}
th,
td {
  padding: 2px 4px;
  white-space: nowrap;
  border-bottom: 1px solid #e3e8ee;
  text-align: left;
}
</style>
