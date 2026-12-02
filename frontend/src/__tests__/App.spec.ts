import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import App from '@/App.vue'
import { useAuthStore } from '@/stores/auth'

class SilentSocket {
  close(): void {}
}

const page = { template: '<div />' }

async function mountApp() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['login', 'monitor', 'history'].map((name) => ({
      path: `/${name}`,
      name,
      component: page,
    })),
  })
  await router.push('/history')
  const wrapper = mount(App, { global: { plugins: [router] } })
  return { wrapper, router }
}

describe('App', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.stubGlobal('WebSocket', SilentSocket)
    setActivePinia(createPinia())
  })
  afterEach(() => vi.unstubAllGlobals())

  it('登入後每個頁面都有 E-Stop（FR-33）', async () => {
    useAuthStore().token = 'jwt'
    const { wrapper } = await mountApp()
    expect(wrapper.find('.estop-button').exists()).toBe(true)
    wrapper.unmount()
  })

  it('登出或 token 過期時導回登入頁（FR-02）', async () => {
    useAuthStore().token = 'jwt'
    const { wrapper, router } = await mountApp()
    useAuthStore().logout()
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/history')
    wrapper.unmount()
  })
})
