<script setup lang="ts">
import ControlPanel from '@/components/control/ControlPanel.vue'
import TrackLayer from '@/components/map/TrackLayer.vue'
import VesselMap from '@/components/map/VesselMap.vue'
import VesselMarker from '@/components/map/VesselMarker.vue'
import WaypointLayer from '@/components/map/WaypointLayer.vue'
import MissionList from '@/components/mission/MissionList.vue'
import WaypointEditor from '@/components/mission/WaypointEditor.vue'
import GaugePanel from '@/components/telemetry/GaugePanel.vue'
import { useVesselStore } from '@/stores/vessel'

const vessel = useVesselStore()
</script>

<template>
  <main class="monitor">
    <VesselMap>
      <TrackLayer :points="vessel.trail" />
      <WaypointLayer />
      <VesselMarker :position="vessel.telemetry" :stale="vessel.vesselLost" center-on-first />
    </VesselMap>
    <aside>
      <GaugePanel />
      <ControlPanel />
      <WaypointEditor />
      <MissionList />
    </aside>
  </main>
</template>

<style scoped>
.monitor {
  display: grid;
  grid-template-columns: 1fr 400px;
  grid-template-rows: 100%;
  height: 100%;
}
aside {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px;
  overflow-y: auto;
}

/* 窄螢幕改成上下排列，由 .app-body 負責整頁捲動 */
@media (max-width: 1024px) {
  .monitor {
    grid-template-columns: 1fr;
    grid-template-rows: minmax(280px, 50dvh) auto;
    height: auto;
  }
  aside {
    overflow-y: visible;
  }
}
</style>
