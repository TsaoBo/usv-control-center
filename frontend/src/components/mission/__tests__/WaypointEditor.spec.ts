import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/missions'
import WaypointEditor from '@/components/mission/WaypointEditor.vue'
import { status } from '@/stores/__tests__/fixtures'
import { useMissionStore } from '@/stores/mission'
import { useVesselStore } from '@/stores/vessel'

import { mission } from './fixtures'

vi.mock('@/api/missions', () => ({
  listMissions: vi.fn(),
  getMission: vi.fn(),
  createMission: vi.fn(),
  updateMission: vi.fn(),
  deleteMission: vi.fn(),
  cloneMission: vi.fn(),
  uploadMission: vi.fn(),
}))

const disabled = (el: { attributes: (n: string) => string | undefined }) =>
  el.attributes('disabled') !== undefined

describe('WaypointEditor', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(api.listMissions).mockResolvedValue([])
  })

  it('新增航點帶預設值，可排序與刪除（FR-20、21）', async () => {
    const store = useMissionStore()
    const wrapper = mount(WaypointEditor)
    store.addWaypoint(25.123456789, 121.1)
    store.addWaypoint(25.2, 121.2)
    await flushPromises()
    expect(store.waypoints[0]).toMatchObject({ lat: 25.1234568, speed_mps: 2, hold_sec: 0 })

    await wrapper.findAll('[data-test="down"]')[0]!.trigger('click')
    expect(store.waypoints.map((w) => w.lat)).toEqual([25.2, 25.1234568])

    await wrapper.findAll('[data-test="remove"]')[0]!.trigger('click')
    expect(wrapper.findAll('[data-test="waypoint-row"]')).toHaveLength(1)
  })

  it.each([
    ['speed', '0.05'],
    ['speed', '3.1'],
    ['speed', ''],
    ['hold', '-1'],
    ['hold', '601'],
  ])('%s 輸入 %s 超出範圍時不能存檔', async (field, value) => {
    const store = useMissionStore()
    store.setName('A')
    store.addWaypoint(25, 121)
    const wrapper = mount(WaypointEditor)
    expect(disabled(wrapper.get('[data-test="save"]'))).toBe(false)
    await wrapper.get(`[data-test="${field}"]`).setValue(value)
    expect(disabled(wrapper.get('[data-test="save"]'))).toBe(true)
    expect(wrapper.get('[data-test="validation"]').text()).toContain('介於')
  })

  it('存檔送出名稱、循環與依序排列的航點（FR-22、23）', async () => {
    vi.mocked(api.createMission).mockResolvedValue(mission())
    const store = useMissionStore()
    const wrapper = mount(WaypointEditor)
    await wrapper.get('[data-test="name"]').setValue(' 港口巡邏 A ')
    await wrapper.get('[data-test="loop"]').setValue(true)
    store.addWaypoint(25.1, 121.7)
    await flushPromises()
    await wrapper.get('[data-test="save"]').trigger('click')
    await flushPromises()
    expect(api.createMission).toHaveBeenCalledWith({
      name: '港口巡邏 A',
      is_loop: true,
      waypoints: [{ lat: 25.1, lon: 121.7, speed_mps: 2, hold_sec: 0 }],
    })
    expect(store.currentId).toBe(7)
    expect(store.waypoints.map((w) => w.lat)).toEqual([25.1, 25.2])
  })

  it('只有已存檔的草稿且船在待命時可以上傳（FR-25）', async () => {
    vi.mocked(api.getMission).mockResolvedValue(mission())
    const store = useMissionStore()
    const vessel = useVesselStore()
    await store.load(7)
    const wrapper = mount(WaypointEditor)
    const upload = wrapper.get('[data-test="upload"]')
    expect(disabled(upload)).toBe(true)

    vessel.applyMessage(status('IDLE'))
    await flushPromises()
    expect(disabled(upload)).toBe(false)
    await upload.trigger('click')
    expect(api.uploadMission).toHaveBeenCalledWith(7)

    vessel.applyMessage(status('RUNNING'))
    await flushPromises()
    expect(disabled(upload)).toBe(true)

    vessel.applyMessage(status('IDLE'))
    store.setName('改名')
    await flushPromises()
    expect(disabled(upload)).toBe(true)
  })

  it('非草稿唯讀，但可以複製成新草稿（FR-23、24）', async () => {
    vi.mocked(api.getMission).mockResolvedValue(mission({ status: 'COMPLETED' }))
    vi.mocked(api.cloneMission).mockResolvedValue(mission({ id: 8 }))
    const store = useMissionStore()
    await store.load(7)
    const wrapper = mount(WaypointEditor)
    store.addWaypoint(1, 2)
    store.removeWaypoint(0)
    expect(store.waypoints).toHaveLength(2)
    expect(disabled(wrapper.get('[data-test="save"]'))).toBe(true)

    await wrapper.get('[data-test="clone"]').trigger('click')
    await flushPromises()
    expect(api.cloneMission).toHaveBeenCalledWith(7)
    expect(store.currentId).toBe(8)
    expect(store.editable).toBe(true)
  })
})
