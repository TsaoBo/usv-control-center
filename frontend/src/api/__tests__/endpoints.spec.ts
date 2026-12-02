import { afterEach, describe, expect, it, vi } from 'vitest'

import { http } from '@/api/client'
import { getTelemetry } from '@/api/history'
import { listMissions } from '@/api/missions'

describe('REST 回應解析', () => {
  afterEach(() => vi.restoreAllMocks())

  it('任務列表讀完所有分頁', async () => {
    const get = vi
      .spyOn(http, 'get')
      .mockResolvedValueOnce({ data: { items: [{ id: 2 }], total: 2 } })
      .mockResolvedValueOnce({ data: { items: [{ id: 1 }], total: 2 } })
    expect((await listMissions()).map((m) => m.id)).toEqual([2, 1])
    expect(get).toHaveBeenLastCalledWith('/missions', { params: { limit: 200, offset: 1 } })
  })

  it('歷史軌跡取出 points', async () => {
    vi.spyOn(http, 'get').mockResolvedValue({
      data: { points: [{ lat: 1 }], total: 1, downsampled: false },
    })
    expect(await getTelemetry({ mission_id: 3 })).toEqual([{ lat: 1 }])
  })
})
