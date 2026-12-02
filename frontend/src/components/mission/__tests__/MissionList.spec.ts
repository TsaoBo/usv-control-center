import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/missions'
import MissionList from '@/components/mission/MissionList.vue'
import { status } from '@/stores/__tests__/fixtures'
import { useMissionStore } from '@/stores/mission'
import { useVesselStore } from '@/stores/vessel'

import { mission } from './fixtures'

vi.mock('@/api/missions', () => ({
  listMissions: vi.fn(),
  getMission: vi.fn(),
  deleteMission: vi.fn(),
}))

const mountList = () => mount(MissionList, { global: { stubs: { teleport: true } } })

describe('MissionList', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(api.listMissions).mockResolvedValue([
      mission(),
      mission({ id: 9, name: '已完成', status: 'COMPLETED' }),
    ])
  })

  it('列出任務並可載入（FR-23）', async () => {
    vi.mocked(api.getMission).mockResolvedValue(mission())
    const wrapper = mountList()
    await flushPromises()
    expect(wrapper.findAll('[data-test="mission-item"]')).toHaveLength(2)
    await wrapper.findAll('[data-test="load"]')[0]!.trigger('click')
    await flushPromises()
    expect(useMissionStore().name).toBe('港口巡邏 A')
  })

  it('只有草稿可刪除，且要先確認', async () => {
    const wrapper = mountList()
    await flushPromises()
    const buttons = wrapper.findAll('[data-test="delete"]')
    expect(buttons[1]!.attributes('disabled')).toBeDefined()
    await buttons[0]!.trigger('click')
    expect(api.deleteMission).not.toHaveBeenCalled()
    await wrapper.get('[data-test="confirm"]').trigger('click')
    expect(api.deleteMission).toHaveBeenCalledWith(7)
  })

  it('船況改變時重新讀取列表，且保留操作訊息', async () => {
    vi.useFakeTimers()
    mountList()
    await flushPromises()
    useMissionStore().notice = '航線已上傳到船上'
    useVesselStore().applyMessage(status('RUNNING'))
    await flushPromises()
    await vi.advanceTimersByTimeAsync(500)
    expect(api.listMissions).toHaveBeenCalledTimes(2)
    expect(useMissionStore().notice).toBe('航線已上傳到船上')
    vi.useRealTimers()
  })
})
