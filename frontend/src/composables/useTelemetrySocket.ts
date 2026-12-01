/**
 * WebSocket 連線（/ws?token=），收到訊息就更新 vessel store。
 * TODO：指數退避重連 1s→2s→4s…最多 10s；每 10 秒送 ping；超過 3 秒沒資料標記失聯（FR-41）。
 */
export function useTelemetrySocket(): void {
  // 尚未實作
}
