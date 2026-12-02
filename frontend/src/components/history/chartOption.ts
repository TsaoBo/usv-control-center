import type { EChartsOption } from 'echarts'

import type { TrackSample } from '@/stores/history'

/** 速度與電量折線圖；cursor 是回放目前的時間點（FR-52、53）。 */
export function buildChartOption(samples: TrackSample[], cursor: number): EChartsOption {
  return {
    // 回放時每秒更新多次，動畫只會讓游標落後
    animation: false,
    legend: { data: ['速度', '電量'] },
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 50, top: 36, bottom: 28 },
    xAxis: { type: 'time' },
    yAxis: [
      { type: 'value', name: 'm/s', min: 0 },
      { type: 'value', name: '%', min: 0, max: 100, splitLine: { show: false } },
    ],
    series: [
      {
        name: '速度',
        type: 'line',
        showSymbol: false,
        data: samples.map((s) => [s.t, s.speed_mps]),
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: '#d71920' },
          data: [{ xAxis: cursor }],
        },
      },
      {
        name: '電量',
        type: 'line',
        showSymbol: false,
        yAxisIndex: 1,
        data: samples.map((s) => [s.t, s.battery_pct]),
      },
    ],
  }
}
