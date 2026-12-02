import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import AlertBar from '@/components/telemetry/AlertBar.vue'
import GaugePanel from '@/components/telemetry/GaugePanel.vue'
import LinkIndicator from '@/components/telemetry/LinkIndicator.vue'
import { status, telemetry } from '@/stores/__tests__/fixtures'
import { useVesselStore } from '@/stores/vessel'

describe('儀表、燈號與通知條', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('顯示速度與節數、航向、電量、狀態、航點（FR-11）', () => {
    const vessel = useVesselStore()
    vessel.applyMessage(telemetry())
    vessel.applyMessage(status('RUNNING', { current_waypoint: 2 }))
    const text = mount(GaugePanel).text()
    for (const part of ['2.00 m/s（3.9 節）', '88°', '76.3%', '航行中', '第 3 點']) {
      expect(text).toContain(part)
    }
  })

  it('顯示 GPS 經緯度，尚無遙測時顯示破折號', () => {
    const vessel = useVesselStore()
    expect(mount(GaugePanel).get('[data-test="gps"]').text()).toBe('—')
    vessel.applyMessage(telemetry())
    expect(mount(GaugePanel).get('[data-test="gps"]').text()).toBe('25.160000, 121.780000')
  })

  it('兩段連線燈號分開顯示（FR-14）', async () => {
    const vessel = useVesselStore()
    const wrapper = mount(LinkIndicator)
    const text = (name: string) => wrapper.get(`[data-test="link-${name}"]`).text()
    expect(text('backend')).toContain('中斷')
    expect(text('vessel')).toContain('未知')

    vessel.setSocketConnected(true)
    vessel.applyMessage(telemetry())
    await wrapper.vm.$nextTick()
    expect(text('backend')).toContain('已連線')
    expect(text('vessel')).toContain('已連線')

    vessel.applyMessage({ type: 'link', vessel_connected: false })
    await wrapper.vm.$nextTick()
    expect(text('backend')).toContain('已連線')
    expect(text('vessel')).toContain('失聯')
  })

  it('失聯時顯示「與船失聯」（FR-41）', async () => {
    const wrapper = mount(AlertBar)
    expect(wrapper.find('[data-test="lost"]').exists()).toBe(false)
    useVesselStore().markTelemetryStale()
    await wrapper.vm.$nextTick()
    expect(wrapper.get('[data-test="lost"]').text()).toBe('與船失聯')
  })

  it.each([
    [20, null],
    [19.9, 'WARN'],
    [10, 'WARN'],
    [9, 'CRITICAL'],
  ])('電量 %s%% 的警告等級為 %s（FR-40）', (battery_pct, level) => {
    useVesselStore().applyMessage(telemetry({ battery_pct }))
    const warning = mount(AlertBar).find('[data-test="battery-warning"]')
    expect(warning.exists()).toBe(level !== null)
    if (level) expect(warning.classes()).toContain(level)
  })

  it('告警以通知條顯示且可關閉（FR-43）', async () => {
    useVesselStore().applyMessage({
      type: 'alert',
      event: 'AUTO_STOP',
      level: 'CRITICAL',
      message: '船已自動停止',
    })
    const wrapper = mount(AlertBar)
    expect(wrapper.get('[data-test="alert"]').text()).toContain('船已自動停止')
    await wrapper.get('button[aria-label="關閉通知"]').trigger('click')
    expect(wrapper.find('[data-test="alert"]').exists()).toBe(false)
  })
})
