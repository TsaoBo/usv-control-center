<script setup lang="ts">
import L from 'leaflet'
import { watch } from 'vue'

import { useMapLayer } from './mapContext'

const props = withDefaults(
  defineProps<{
    points: readonly { lat: number; lon: number }[]
    color?: string
    // 歷史查詢時把視野移到整條軌跡
    fit?: boolean
  }>(),
  { color: '#0b63ce', fit: false },
)

useMapLayer((map) => {
  const line = L.polyline([], { color: props.color, weight: 3, opacity: 0.7 }).addTo(map)
  const stop = watch(
    () => props.points,
    (points) => {
      line.setLatLngs(points.map((p): L.LatLngTuple => [p.lat, p.lon]))
      if (props.fit && points.length) map.fitBounds(line.getBounds(), { padding: [30, 30] })
    },
    { immediate: true },
  )
  return () => {
    stop()
    line.remove()
  }
})
</script>

<template>
  <span hidden />
</template>
