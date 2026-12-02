import type { Map as LeafletMap } from 'leaflet'
import { inject, onBeforeUnmount, shallowRef, watch, type InjectionKey, type ShallowRef } from 'vue'

export const MAP_KEY: InjectionKey<ShallowRef<LeafletMap | null>> = Symbol('leaflet-map')

/**
 * 子圖層掛載早於父元件建立地圖，所以等地圖就緒才呼叫 setup；
 * setup 回傳的清除函式在元件卸載時執行。
 */
export function useMapLayer(setup: (map: LeafletMap) => () => void): void {
  const mapRef = inject(MAP_KEY, shallowRef(null))
  let cleanup: (() => void) | undefined
  const stop = watch(
    mapRef,
    (map) => {
      if (map && !cleanup) cleanup = setup(map)
    },
    { immediate: true },
  )
  onBeforeUnmount(() => {
    stop()
    cleanup?.()
  })
}
