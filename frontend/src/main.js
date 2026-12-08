import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import { startSendingOutbox } from './lib/api.js'

createApp(App).mount('#app')
startSendingOutbox()

// Cache the app so it opens without the hub (public/sw.js). Browsers only allow
// this over https or on localhost; elsewhere answers still wait in the outbox.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {})
}
