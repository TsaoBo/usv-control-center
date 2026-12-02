import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { postCommand } from '@/api/commands'
import ControlPanel from '@/components/control/ControlPanel.vue'
import { status } from '@/stores/__tests__/fixtures'
import { useVesselStore } from '@/stores/vessel'
import type { VesselState } from '@/types'

vi.mock('@/api/commands', () => ({ postCommand: vi.fn() }))

const mountPanel = () => mount(ControlPanel, { global: { stubs: { teleport: true } } })

describe('ControlPanel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(postCommand)
      .mockReset()
      .mockResolvedValue({ accepted: true, message: '', state: 'IDLE', latency_ms: 5 })
  })

  it.each<[VesselState, string[]]>([
    ['IDLE', ['START']],
    ['RUNNING', ['STOP']],
    ['PAUSED', ['RESUME']],
    ['ESTOP_LOCKED', ['RESET_ESTOP']],
  ])('%s 狀態只啟用對應按鈕（FR-35）', (state, enabled) => {
    useVesselStore().applyMessage(status(state))
    const buttons = mountPanel().findAll('[data-command]')
    const active = buttons.filter((b) => b.attributes('disabled') === undefined)
    expect(active.map((b) => b.attributes('data-command'))).toEqual(enabled)
  })

  it('按下啟動送出指令並顯示結果', async () => {
    useVesselStore().applyMessage(status('IDLE'))
    const wrapper = mountPanel()
    await wrapper.get('[data-command="START"]').trigger('click')
    await flushPromises()
    expect(postCommand).toHaveBeenCalledWith('START')
    expect(wrapper.text()).toContain('啟動：成功')
  })

  it('解除鎖定要先確認才送出（FR-34）', async () => {
    useVesselStore().applyMessage(status('ESTOP_LOCKED'))
    const wrapper = mountPanel()
    await wrapper.get('[data-command="RESET_ESTOP"]').trigger('click')
    expect(postCommand).not.toHaveBeenCalled()
    await wrapper.get('[data-test="cancel"]').trigger('click')
    expect(postCommand).not.toHaveBeenCalled()

    await wrapper.get('[data-command="RESET_ESTOP"]').trigger('click')
    await wrapper.get('[data-test="confirm"]').trigger('click')
    expect(postCommand).toHaveBeenCalledWith('RESET_ESTOP')
  })
})
