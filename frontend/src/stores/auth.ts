import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import * as authApi from '@/api/auth'

export const AUTH_STORAGE_KEY = 'usv.auth'
const MAX_TIMER_MS = 2 ** 31 - 1

interface Session {
  token: string
  expiresAt: string
}

function loadSession(): Session | null {
  try {
    const session = JSON.parse(localStorage.getItem(AUTH_STORAGE_KEY) ?? 'null') as Session | null
    return session && Date.parse(session.expiresAt) > Date.now() ? session : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(null)
  const isLoggedIn = computed(() => token.value !== null)
  let expiryTimer: ReturnType<typeof setTimeout> | undefined

  // 沒有任何請求時 token 也會過期，所以另外計時
  function applySession(session: Session): void {
    clearTimeout(expiryTimer)
    token.value = session.token
    const remaining = Date.parse(session.expiresAt) - Date.now()
    expiryTimer = setTimeout(logout, Math.min(Math.max(remaining, 0), MAX_TIMER_MS))
  }

  async function login(username: string, password: string): Promise<void> {
    const response = await authApi.login(username, password)
    const session = { token: response.access_token, expiresAt: response.expires_at }
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session))
    applySession(session)
  }

  function logout(): void {
    clearTimeout(expiryTimer)
    localStorage.removeItem(AUTH_STORAGE_KEY)
    token.value = null
  }

  const saved = loadSession()
  if (saved) applySession(saved)

  return { token, isLoggedIn, login, logout }
})
