import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { login } from '@/api/auth'
import { useAuthStore } from '@/stores/auth'
import LoginView from '@/views/LoginView.vue'

const push = vi.fn()
vi.mock('@/api/auth', () => ({ login: vi.fn() }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: { redirect: '/history' } }),
  useRouter: () => ({ push }),
}))

async function submit() {
  const wrapper = mount(LoginView)
  await wrapper.get('input[name="username"]').setValue('admin')
  await wrapper.get('input[name="password"]').setValue('pw')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  return wrapper
}

describe('LoginView', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    push.mockReset()
  })

  it('登入成功後回到原本要去的頁面', async () => {
    vi.mocked(login).mockResolvedValue({
      access_token: 'jwt',
      expires_at: new Date(Date.now() + 60000).toISOString(),
    })
    await submit()
    expect(login).toHaveBeenCalledWith('admin', 'pw')
    expect(useAuthStore().isLoggedIn).toBe(true)
    expect(push).toHaveBeenCalledWith('/history')
  })

  it('帳密錯誤時顯示訊息', async () => {
    const response = { status: 401, data: {} } as AxiosResponse
    vi.mocked(login).mockRejectedValue(new AxiosError('no', 'ERR', undefined, undefined, response))
    const wrapper = await submit()
    expect(wrapper.text()).toContain('帳號或密碼錯誤')
    expect(push).not.toHaveBeenCalled()
  })
})
