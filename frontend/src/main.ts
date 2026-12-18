import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import { useSiteStore } from './stores/site'
import { useThemeStore } from './stores/theme'
import { isReadingPath } from './utils/surface'
import './styles/tokens.css'
import './styles/base.css'
import './styles/markdown.css'
import './styles/components.css'
import './styles/aurora.css'
import './styles/motion.css'

// Set before the first paint: otherwise a reading page renders with the
// neutral token palette and then snaps to the Aurora layer once App mounts.
document.documentElement.dataset.surface = isReadingPath(window.location.pathname)
  ? 'reading'
  : 'admin'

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
