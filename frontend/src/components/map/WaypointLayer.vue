<script setup lang="ts">
import L from 'leaflet'
import { watch } from 'vue'

import { useMissionStore } from '@/stores/mission'

import { useMapLayer } from './mapContext'

const mission = useMissionStore()

useMapLayer((map) => {
  const group = L.layerGroup().addTo(map)

  function draw(): void {
    group.clearLayers()
    const path = mission.waypoints.map((wp): L.LatLngTuple => [wp.lat, wp.lon])
    // 循環任務畫回第一點
    if (mission.isLoop && path.length > 2) path.push(path[0]!)
    L.polyline(path, { color: '#e67e22', weight: 2, dashArray: '6 4' }).addTo(group)
    mission.waypoints.forEach((wp, index) => {
      const marker = L.marker([wp.lat, wp.lon], {
        draggable: mission.editable,
        icon: L.divIcon({
          className: 'waypoint-icon',
          html: String(index + 1),
          iconSize: [24, 24],
          iconAnchor: [12, 12],
        }),
      })
      marker.on('dragend', () => {
        const { lat, lng } = marker.getLatLng().wrap()
        mission.updateWaypoint(index, { lat, lon: lng })
      })
      marker.addTo(group)
    })
  }

  function onClick(event: L.LeafletMouseEvent): void {
    const { lat, lng } = event.latlng.wrap()
    mission.addWaypoint(lat, lng)
  }
  map.on('click', onClick)

  const stop = watch(() => [mission.waypoints, mission.isLoop, mission.editable], draw, {
    deep: true,
    immediate: true,
  })
  // 載入另一個任務時移到該航線
  const stopFit = watch(
    () => mission.currentId,
    () => {
      if (mission.dirty || !mission.waypoints.length) return
      const bounds = L.latLngBounds(mission.waypoints.map((wp) => [wp.lat, wp.lon]))
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 16 })
    },
    { flush: 'post' },
  )

  return () => {
    stop()
    stopFit()
    map.off('click', onClick)
    group.remove()
  }
})
</script>

<template>
  <span hidden />
</template>

<style>
.waypoint-icon {
  border: 2px solid #fff;
  border-radius: 50%;
  background: #e67e22;
  color: #fff;
  font-weight: bold;
  line-height: 20px;
  text-align: center;
}
</style>
