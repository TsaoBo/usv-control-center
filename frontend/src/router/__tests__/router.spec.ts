import { describe, expect, it } from 'vitest'

import { routes } from '@/router'

describe('routes', () => {
  it('包含三個主要頁面', () => {
    const names = routes.map((r) => r.name).filter(Boolean)
    expect(names).toEqual(['login', 'monitor', 'history'])
  })

  it('根路徑導向監控頁', () => {
    expect(routes.find((r) => r.path === '/')?.redirect).toBe('/monitor')
  })
})
