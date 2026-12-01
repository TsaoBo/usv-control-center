import axios from 'axios'

/**
 * 所有 REST 呼叫都透過這個 instance。元件不直接使用 axios（CLAUDE.md 程式風格）。
 * TODO（auth 負責人）：request interceptor 帶上 JWT；收到 401 時清除登入狀態並導回 /login。
 */
export const http = axios.create({
  baseURL: '/api',
  timeout: 5000,
})
