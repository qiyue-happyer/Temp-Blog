import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import { useSiteStore } from './stores/site'
import { useThemeStore } from './stores/theme'
import './styles/tokens.css'
import './styles/cloudscape.css'
import './styles/base.css'
import './styles/markdown.css'
import './styles/components.css'
import './styles/motion.css'

async function bootstrap(): Promise<void> {
  const app = createApp(App)
  const pinia = createPinia()

  app.use(pinia)

  const theme = useThemeStore(pinia)
  theme.init()

  const site = useSiteStore(pinia)
  const auth = useAuthStore(pinia)

  // Resolve branding and the session before the first paint so the router
  // guard can decide between "private site" and "public site" without a flash.
  await Promise.all([site.load(), auth.bootstrap()])

  app.use(router)
  await router.isReady()
  app.mount('#app')
}

void bootstrap()
