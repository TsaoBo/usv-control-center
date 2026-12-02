import { flushPromises, mount } from '@vue/test-utils'
import L from 'leaflet'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { h } from 'vue'

import VesselMap from '@/components/map/VesselMap.vue'
import VesselMarker from '@/components/map/VesselMarker.vue'
import WaypointLayer from '@/components/map/WaypointLayer.vue'
import { useMissionStore } from '@/stores/mission'

describe('地圖圖層', () => {
  let map: L.Map

  beforeEach(() => {
    setActivePinia(createPinia())
    const create = L.map
    vi.spyOn(L, 'map').mockImplementation((...args) => (map = create(...args)))
  })
  afterEach(() => vi.restoreAllMocks())

  it('船圖示依航向旋轉（FR-10）', async () => {
    const wrapper = mount(
      {
        props: { heading: { type: Number, required: true } },
        setup: (props: { heading: number }) => () =>
          h(VesselMap, null, {
            default: () =>
              h(VesselMarker, {
                position: { lat: 25.16, lon: 121.78, heading_deg: props.heading },
              }),
          }),
      },
      { props: { heading: 90 }, attachTo: document.body },
    )
    await flushPromises()
    const rotor = () => wrapper.element.querySelector('.vessel-rotor') as HTMLElement
    expect(rotor().style.transform).toBe('rotate(90deg)')
    await wrapper.setProps({ heading: 180 })
    expect(rotor().style.transform).toBe('rotate(180deg)')
    wrapper.unmount()
  })

  it('點擊地圖新增航點並顯示序號（FR-20）', async () => {
    const wrapper = mount(VesselMap, {
      slots: { default: () => h(WaypointLayer) },
      attachTo: document.body,
    })
    await flushPromises()
    map.fire('click', { latlng: L.latLng(25.1, 121.7) })
    map.fire('click', { latlng: L.latLng(25.2, 121.8) })
    await flushPromises()
    expect(useMissionStore().waypoints).toHaveLength(2)
    const icons = [...wrapper.element.querySelectorAll('.waypoint-icon')]
    expect(icons.map((i) => i.textContent)).toEqual(['1', '2'])

    useMissionStore().removeWaypoint(0)
    await flushPromises()
    expect(wrapper.element.querySelectorAll('.waypoint-icon')).toHaveLength(1)
    wrapper.unmount()
  })

  it('拖曳航點更新位置', async () => {
    const mission = useMissionStore()
    mission.addWaypoint(25.1, 121.7)
    const wrapper = mount(VesselMap, {
      slots: { default: () => h(WaypointLayer) },
      attachTo: document.body,
    })
    await flushPromises()
    const markers: L.Marker[] = []
    map.eachLayer((layer) => {
      if (layer instanceof L.Marker) markers.push(layer)
    })
    markers[0]!.setLatLng([25.3, 121.9]).fire('dragend')
    expect(mission.waypoints[0]).toMatchObject({ lat: 25.3, lon: 121.9 })
    wrapper.unmount()
  })
})
