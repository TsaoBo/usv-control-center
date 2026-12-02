import type { CommandRequest, CommandResult, CommandType } from '@/types'

import { http } from './client'

export async function postCommand(type: CommandType): Promise<CommandResult> {
  const body: CommandRequest = { type }
  const { data } = await http.post<CommandResult>('/commands', body)
  return data
}
