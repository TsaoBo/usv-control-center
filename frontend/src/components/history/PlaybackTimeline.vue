<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'

import { COMMAND_LABELS, formatDateTime } from '@/composables/useFormat'
import { PLAYBACK_SPEEDS, useHistoryStore } from '@/stores/history'

const TICK_MS = 100

const history = useHistoryStore()

const markers = computed(() => {
  const span = history.endTime - history.startTime
  if (span <= 0) return []
  const items = [
    ...history.commands.map((c) => ({
      key: `c${c.id}`,
      kind: 'command',
      ts: Date.parse(c.ts),
      label: `指令：${COMMAND_LABELS[c.command]}${c.accepted ? '' : '（拒絕）'}`,
    })),
    ...history.events.map((e) => ({
      key: `e${e.id}`,
      kind: e.level,
      ts: Date.parse(e.ts),
      label: `告警：${e.message}`,
    })),
  ]
  // 指令可能略早於第一筆遙測，貼齊兩端顯示
  return items.map((item) => ({
    ...item,
    percent: Math.min(Math.max((item.ts - history.startTime) / span, 0), 1) * 100,
  }))
})

let timer: ReturnType<typeof setInterval> | undefined
let last = 0

onMounted(() => {
  last = Date.now()
  // 用實際經過時間推進，分頁在背景被降頻時回放速度仍正確
  timer = setInterval(() => {
    const now = Date.now()
    history.tick(now - last)
    last = now
  }, TICK_MS)
})

onBeforeUnmount(() => {
  clearInterval(timer)
  history.pause()
})

function onSeek(event: Event): void {
  history.seek(Number((event.target as HTMLInputElement).value))
}
</script>

<template>
  <section class="panel">
    <div class="controls">
      <button
        type="button"
        data-test="play"
        :disabled="history.samples.length < 2"
        @click="history.playing ? history.pause() : history.play()"
      >
        {{ history.playing ? '暫停' : '播放' }}
      </button>
      <button
        v-for="value in PLAYBACK_SPEEDS"
        :key="value"
        type="button"
        :data-speed="value"
        :class="{ selected: history.speed === value }"
        :aria-pressed="history.speed === value"
        @click="history.setSpeed(value)"
      >
        {{ value }}x
      </button>
      <span data-test="current-time">{{ formatDateTime(history.currentTime) }}</span>
    </div>
    <div class="track">
      <input
        type="range"
        aria-label="回放時間軸"
        :min="history.startTime"
        :max="history.endTime"
        step="1"
        :value="history.currentTime"
        @input="onSeek"
      />
      <button
        v-for="marker in markers"
        :key="marker.key"
        type="button"
        class="marker"
        :class="marker.kind"
        :style="{ left: `${marker.percent}%` }"
        :title="`${formatDateTime(marker.ts)} ${marker.label}`"
        :aria-label="marker.label"
        @click="history.seek(marker.ts)"
      />
    </div>
  </section>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.controls span {
  margin-left: auto;
}
.selected {
  background: #0b63ce;
  color: #fff;
}
.track {
  position: relative;
  padding-bottom: 14px;
}
.track input {
  width: 100%;
  margin: 8px 0 0;
}
.marker {
  position: absolute;
  bottom: 0;
  width: 8px;
  height: 12px;
  padding: 0;
  border: none;
  transform: translateX(-50%);
}
.marker.command {
  background: #0b63ce;
}
.marker.INFO {
  background: #5dade2;
}
.marker.WARN {
  background: #e6a700;
}
.marker.CRITICAL {
  background: #d71920;
}
</style>
