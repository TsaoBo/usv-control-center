import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { postCommand } from '@/api/commands'
import EStopButton from '@/components/control/EStopButton.vue'
import { status } from '@/stores/__tests__/fixtures'
import { useVesselStore } from '@/stores/vessel'
import type { VesselState } from '@/types'

vi.mock('@/api/commands', () => ({ postCommand: vi.fn() }))

describe('EStopButton', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(postCommand).mockReset()
  })

  it.each<VesselState | null>([null, 'IDLE', 'RUNNING', 'PAUSED', 'ESTOP_LOCKED'])(
    '狀態 %s 時可以按（FR-33）',
    async (state) => {
      vi.mocked(postCommand).mockReturnValue(new Promise(() => {}))
      if (state) useVesselStore().applyMessage(status(state))
      const wrapper = mount(EStopButton)
      const button = wrapper.get('button')
      // 連按時每一次都要送出
      await button.trigger('click')
      await button.trigger('click')
      expect(button.attributes('disabled')).toBeUndefined()
      expect(postCommand).toHaveBeenCalledTimes(2)
    },
  )

  it('沒有確認結果時顯示紅色「E-Stop 未確認」', async () => {
    vi.mocked(postCommand).mockRejectedValue(new Error('down'))
    const wrapper = mount(EStopButton)
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe('E-Stop 未確認')
  })
})
