import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

// TODO：login()、logout()、token 持久化（FR-01、02）
export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(null)
  const isLoggedIn = computed(() => token.value !== null)
  return { token, isLoggedIn }
})
