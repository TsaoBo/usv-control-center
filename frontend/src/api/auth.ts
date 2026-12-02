import { http } from './client'

export interface LoginResponse {
  access_token: string
  expires_at: string // ISO 8601 UTC
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const { data } = await http.post<LoginResponse>('/auth/login', { username, password })
  return data
}
