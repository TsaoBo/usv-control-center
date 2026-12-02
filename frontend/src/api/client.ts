import axios, { isAxiosError } from 'axios'

import type { ErrorResponse } from '@/types'

/** 所有 REST 呼叫都透過這個 instance。元件不直接使用 axios（CLAUDE.md 程式風格）。 */
export const http = axios.create({
  baseURL: '/api',
  timeout: 5000,
})

export interface AuthHandlers {
  getToken: () => string | null
  onUnauthorized: () => void
}

// 由 main.ts 注入，避免 api 層反向依賴 store
let handlers: AuthHandlers = { getToken: () => null, onUnauthorized: () => {} }

export function setAuthHandlers(next: AuthHandlers): void {
  handlers = next
}

http.interceptors.request.use((config) => {
  const token = handlers.getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(undefined, (error: unknown) => {
  // 登入端點的 401 是帳密錯誤，不是 token 過期
  if (
    isAxiosError(error) &&
    error.response?.status === 401 &&
    error.config?.url !== '/auth/login'
  ) {
    handlers.onUnauthorized()
  }
  return Promise.reject(error)
})

/** 取出後端統一錯誤格式的訊息（architecture.md 8.1）。 */
export function apiErrorMessage(error: unknown, fallback = '操作失敗'): string {
  if (isAxiosError<ErrorResponse>(error)) {
    const message = error.response?.data?.error?.message
    if (message) return message
    if (!error.response) return '無法連線到後端'
    return `${fallback}（HTTP ${error.response.status}）`
  }
  return fallback
}
