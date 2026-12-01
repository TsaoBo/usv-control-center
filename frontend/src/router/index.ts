import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

export const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/monitor' },
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
  { path: '/monitor', name: 'monitor', component: () => import('@/views/MonitorView.vue') },
  { path: '/history', name: 'history', component: () => import('@/views/HistoryView.vue') },
]

// TODO：beforeEach 守衛，未登入導向 /login（FR-02）
export const router = createRouter({
  history: createWebHistory(),
  routes,
})
