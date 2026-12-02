<script setup lang="ts">
import L from 'leaflet'
import { onMounted, onUnmounted, provide, ref, shallowRef } from 'vue'

import { MAP_KEY } from './mapContext'

// 基隆港外海（requirements.md 第 7 節）
const DEFAULT_CENTER: L.LatLngTuple = [25.16, 121.78]

const container = ref<HTMLElement | null>(null)
const map = shallowRef<L.Map | null>(null)
provide(MAP_KEY, map)

let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  const instance = L.map(container.value).setView(DEFAULT_CENTER, 14)
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(instance)
  map.value = instance
  // 告警列出現或消失會改變地圖高度
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => instance.invalidateSize())
    observer.observe(container.value)
  }
})

// 用 onUnmounted：要等子圖層清除完才能移除地圖
onUnmounted(() => {
  observer?.disconnect()
  map.value?.remove()
  map.value = null
})
</script>

<template>
  <div ref="container" class="vessel-map">
    <slot />
  </div>
</template>

<style scoped>
.vessel-map {
  width: 100%;
  height: 100%;
}
</style>
