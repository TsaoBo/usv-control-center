<script setup lang="ts">
import HistoryQuery from '@/components/history/HistoryQuery.vue'
import HistoryRecords from '@/components/history/HistoryRecords.vue'
import PlaybackTimeline from '@/components/history/PlaybackTimeline.vue'
import TelemetryChart from '@/components/history/TelemetryChart.vue'
import TrackLayer from '@/components/map/TrackLayer.vue'
import VesselMap from '@/components/map/VesselMap.vue'
import VesselMarker from '@/components/map/VesselMarker.vue'
import { useHistoryStore } from '@/stores/history'

const history = useHistoryStore()
</script>

<template>
  <main class="history">
    <aside>
      <HistoryQuery />
    </aside>
    <div class="result">
      <p v-if="history.loading" role="status">查詢中…</p>
      <p v-if="history.error" class="error-text" role="alert">{{ history.error }}</p>
      <p v-if="history.queried && !history.samples.length" class="muted">查無軌跡資料</p>
      <div class="map">
        <VesselMap>
          <TrackLayer :points="history.samples" fit />
          <VesselMarker :position="history.currentSample" />
        </VesselMap>
      </div>
      <template v-if="history.samples.length">
        <PlaybackTimeline />
        <TelemetryChart />
      </template>
    </div>
    <aside v-if="history.selectedMissionId !== null">
      <HistoryRecords />
    </aside>
  </main>
</template>

<style scoped>
.history {
  display: flex;
  height: 100%;
}
aside {
  width: 300px;
  padding: 8px;
  overflow-y: auto;
}
.result {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 8px 0;
}
.result p {
  margin: 0;
}
.map {
  flex: 1;
  min-height: 200px;
}

@media (max-width: 1024px) {
  .history {
    flex-direction: column;
    height: auto;
  }
  aside {
    width: 100%;
    overflow-y: visible;
  }
  .result {
    padding: 0 8px;
  }
  .map {
    flex: none;
    height: 50dvh;
    min-height: 280px;
  }
}
</style>
