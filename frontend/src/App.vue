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
      <strong class="brand">USV 控制中心</strong>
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
/* 窄螢幕下表格寬度超過面板時，只讓表格本身橫向捲動，不撐破版面 */
.table-scroll {
  overflow-x: auto;
}
</style>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  height: 100vh;
  /* 手機瀏覽器的網址列會讓 100vh 超出可視範圍，底部內容被蓋住 */
  height: 100dvh;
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

/* header 固定在 .app-body 之外，內容捲動時 E-Stop 仍留在畫面上（CLAUDE.md 規則 6） */
@media (max-width: 1024px) {
  .app-header {
    flex-wrap: wrap;
    gap: 8px 16px;
    padding: 6px 12px;
  }
  .app-body {
    overflow-y: auto;
  }
}

@media (max-width: 640px) {
  .brand {
    order: 1;
  }
  .app-header :deep(.estop) {
    order: 2;
    margin-left: auto;
  }
  .app-header nav {
    order: 3;
  }
  .logout {
    order: 4;
  }
  .app-header :deep(.links) {
    order: 5;
    width: 100%;
  }
}
</style>
