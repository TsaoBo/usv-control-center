<script setup lang="ts">
import { watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import EStopButton from '@/components/control/EStopButton.vue'
import AlertBar from '@/components/telemetry/AlertBar.vue'
import LinkIndicator from '@/components/telemetry/LinkIndicator.vue'
import { useTelemetrySocket } from '@/composables/useTelemetrySocket'
import { useAuthStore } from '@/stores/auth'
import { useVesselStore } from '@/stores/vessel'

const auth = useAuthStore()
const vessel = useVesselStore()
const route = useRoute()
const router = useRouter()

useTelemetrySocket()

// 手動登出與 token 過期都走這裡（FR-02）
watch(
  () => auth.isLoggedIn,
  (loggedIn) => {
    if (loggedIn) return
    vessel.reset()
    void router.push({ name: 'login', query: { redirect: route.fullPath } })
  },
)
</script>

<template>
  <div class="app">
    <header v-if="auth.isLoggedIn" class="app-header">
      <strong>USV 控制中心</strong>
      <nav>
        <RouterLink to="/monitor">監控</RouterLink>
        <RouterLink to="/history">歷史</RouterLink>
      </nav>
      <LinkIndicator />
      <button type="button" class="logout" @click="auth.logout()">登出</button>
      <EStopButton />
    </header>
    <AlertBar v-if="auth.isLoggedIn" />
    <div class="app-body">
      <RouterView />
    </div>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
}
body {
  margin: 0;
  font-family: 'Segoe UI', 'Microsoft JhengHei', sans-serif;
  font-size: 14px;
  color: #1d2733;
  background: #eef1f5;
}
button,
input,
select {
  font: inherit;
}
button {
  padding: 4px 10px;
  border: 1px solid #9aa7b5;
  border-radius: 4px;
  background: #fff;
  cursor: pointer;
}
button:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}
.panel {
  padding: 10px 12px;
  border-radius: 6px;
  background: #fff;
}
.panel h2 {
  margin: 0 0 8px;
  font-size: 15px;
}
.error-text {
  color: #c0392b;
}
.muted {
  color: #6b7785;
}
</style>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  height: 100vh;
}
/* 高於地圖控制項與對話框遮罩，E-Stop 才能永遠按得到 */
.app-header {
  position: relative;
  z-index: 2000;
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 6px 16px;
  background: #fff;
  border-bottom: 1px solid #cfd6de;
}
.app-header nav {
  display: flex;
  gap: 12px;
}
.app-header nav a.router-link-active {
  font-weight: bold;
}
.logout {
  margin-left: auto;
}
.app-body {
  flex: 1;
  min-height: 0;
}
</style>
