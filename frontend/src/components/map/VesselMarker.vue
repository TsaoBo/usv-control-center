<script setup lang="ts">
import L from 'leaflet'
import { watch } from 'vue'

import { useMapLayer } from './mapContext'

const props = withDefaults(
  defineProps<{
    position: { lat: number; lon: number; heading_deg: number } | null
    stale?: boolean
    // 第一次取得船位時是否把地圖移過去
    centerOnFirst?: boolean
  }>(),
  { stale: false, centerOnFirst: false },
)

// 圖示朝上代表正北，與 heading_deg 的 0 度一致
const SHIP_SVG =
  '<svg viewBox="0 0 24 24" width="32" height="32">' +
  '<path d="M12 1 L19 21 L12 17 L5 21 Z" fill="#0b63ce" stroke="#fff" stroke-width="1.5"/></svg>'

useMapLayer((map) => {
  const marker = L.marker([0, 0], {
    icon: L.divIcon({
      className: 'vessel-icon',
      html: `<div class="vessel-rotor">${SHIP_SVG}</div>`,
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    }),
    interactive: false,
    zIndexOffset: 1000,
  })
  let centered = false
  const stop = watch(
    () => [props.position, props.stale] as const,
    ([position, stale]) => {
      if (!position) {
        marker.remove()
        return
      }
      const latLng: L.LatLngTuple = [position.lat, position.lon]
      marker.setLatLng(latLng)
      if (!map.hasLayer(marker)) marker.addTo(map)
      const rotor = marker.getElement()?.querySelector<HTMLElement>('.vessel-rotor')
      if (rotor) {
        rotor.style.transform = `rotate(${position.heading_deg}deg)`
        rotor.style.opacity = stale ? '0.4' : '1'
      }
      if (props.centerOnFirst && !centered) {
        centered = true
        map.setView(latLng, map.getZoom())
      }
    },
    { immediate: true },
  )
  return () => {
    stop()
    marker.remove()
  }
})
</script>

<template>
  <span hidden />
</template>

<style>
.vessel-rotor {
  width: 32px;
  height: 32px;
}
</style>
