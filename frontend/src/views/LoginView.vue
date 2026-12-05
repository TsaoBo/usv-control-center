<script setup lang="ts">
import { isAxiosError } from 'axios'
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiErrorMessage } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const error = ref('')
const submitting = ref(false)

async function submit(): Promise<void> {
  error.value = ''
  submitting.value = true
  try {
    await auth.login(username.value, password.value)
    const redirect = route.query.redirect
    await router.push(typeof redirect === 'string' ? redirect : '/monitor')
  } catch (e) {
    error.value =
      isAxiosError(e) && e.response?.status === 401
        ? '帳號或密碼錯誤'
        : apiErrorMessage(e, '登入失敗')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="login">
    <form class="panel" @submit.prevent="submit">
      <h1>USV 控制中心</h1>
      <label>
        帳號
        <input v-model="username" name="username" autocomplete="username" required />
      </label>
      <label>
        密碼
        <input
          v-model="password"
          name="password"
          type="password"
          autocomplete="current-password"
          required
        />
      </label>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <button type="submit" :disabled="submitting">{{ submitting ? '登入中…' : '登入' }}</button>
    </form>
  </main>
</template>

<style scoped>
.login {
  display: flex;
  justify-content: center;
  padding-top: 15vh;
}
form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: min(320px, 100% - 32px);
  padding: 24px;
}
h1 {
  margin: 0;
  font-size: 20px;
}
label {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
input {
  padding: 6px 8px;
}
</style>
