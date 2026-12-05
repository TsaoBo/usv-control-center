<script setup lang="ts">
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { computed } from 'vue'
import VChart from 'vue-echarts'

import { useHistoryStore } from '@/stores/history'

import { buildChartOption } from './chartOption'

use([
  CanvasRenderer,
  LineChart,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
])

const history = useHistoryStore()
const option = computed(() => buildChartOption(history.samples, history.currentTime))
</script>

<template>
  <section class="panel chart">
    <VChart :option="option" autoresize />
  </section>
</template>

<style scoped>
.chart {
  height: 220px;
}
@media (max-width: 640px) {
  .chart {
    height: 180px;
  }
}
</style>
