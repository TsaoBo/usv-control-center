import 'leaflet/dist/leaflet.css'

import { createPinia } from 'pinia'
import { createApp } from 'vue'

import { setAuthHandlers } from './api/client'
import App from './App.vue'
import { router } from './router'
import { useAuthStore } from './stores/auth'

const pinia = createPinia()
const app = createApp(App).use(pinia)

const auth = useAuthStore(pinia)
setAuthHandlers({ getToken: () => auth.token, onUnauthorized: auth.logout })

app.use(router).mount('#app')
