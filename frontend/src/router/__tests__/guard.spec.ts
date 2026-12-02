import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { router } from '@/router'
import { useAuthStore } from '@/stores/auth'

describe('路由守衛（FR-02）', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('未登入導向登入頁並記住目的地', async () => {
    await router.push('/history')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/history')
  })

  it('已登入可進入頁面，且不再停留在登入頁', async () => {
    useAuthStore().token = 'jwt'
    await router.push('/monitor')
    expect(router.currentRoute.value.name).toBe('monitor')
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('monitor')
  })
})
