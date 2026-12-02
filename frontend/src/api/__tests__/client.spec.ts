import { AxiosError, type AxiosAdapter, type AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { apiErrorMessage, http, setAuthHandlers } from '@/api/client'

function failWith(status: number): AxiosAdapter {
  return async (config) => {
    const response = { status, data: { error: { code: 'X', message: '原因' } } } as AxiosResponse
    throw new AxiosError('failed', 'ERR_BAD_REQUEST', config, undefined, response)
  }
}

describe('api client', () => {
  const onUnauthorized = vi.fn()
  beforeEach(() => {
    onUnauthorized.mockReset()
    setAuthHandlers({ getToken: () => 'jwt', onUnauthorized })
  })

  it('請求帶上 Bearer token', async () => {
    let header: unknown
    await http.get('/missions', {
      adapter: async (config) => {
        header = config.headers.Authorization
        return { data: [], status: 200, statusText: 'OK', headers: {}, config }
      },
    })
    expect(header).toBe('Bearer jwt')
  })

  it('401 觸發登出，並取得後端錯誤訊息', async () => {
    const error: unknown = await http.get('/missions', { adapter: failWith(401) }).catch((e) => e)
    expect(onUnauthorized).toHaveBeenCalledOnce()
    expect(apiErrorMessage(error)).toBe('原因')
  })

  it('登入失敗的 401 不當成 token 過期', async () => {
    await http.post('/auth/login', {}, { adapter: failWith(401) }).catch(() => {})
    expect(onUnauthorized).not.toHaveBeenCalled()
  })
})
