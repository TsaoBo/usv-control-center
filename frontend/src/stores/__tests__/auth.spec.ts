import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { login } from '@/api/auth'
import { AUTH_STORAGE_KEY, useAuthStore } from '@/stores/auth'

vi.mock('@/api/auth', () => ({ login: vi.fn() }))

describe('auth store', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    localStorage.clear()
    setActivePinia(createPinia())
    vi.mocked(login).mockResolvedValue({
      access_token: 'jwt',
      expires_at: new Date(Date.now() + 60000).toISOString(),
    })
  })
  afterEach(() => vi.useRealTimers())

  it('登入後保存 token，重新整理仍在', async () => {
    await useAuthStore().login('admin', 'pw')
    setActivePinia(createPinia())
    expect(useAuthStore().token).toBe('jwt')
  })

  it('token 到期自動登出（FR-02）', async () => {
    const auth = useAuthStore()
    await auth.login('admin', 'pw')
    vi.advanceTimersByTime(60000)
    expect(auth.isLoggedIn).toBe(false)
    expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull()
  })

  it('不載入已過期的 token', () => {
    localStorage.setItem(
      AUTH_STORAGE_KEY,
      JSON.stringify({ token: 'old', expiresAt: '2000-01-01T00:00:00Z' }),
    )
    expect(useAuthStore().isLoggedIn).toBe(false)
  })
})
