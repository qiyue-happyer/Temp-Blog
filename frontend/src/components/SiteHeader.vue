<script setup lang="ts">
import { CollapsibleContent, CollapsibleRoot, CollapsibleTrigger } from 'reka-ui'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ThemeToggle from '@/components/ThemeToggle.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

/** Fallback nav when the config has no custom links yet. */
const fallback = [
  { label: '首页', to: '/' },
  { label: '归档', to: '/archive' },
  { label: '标签', to: '/tags' },
  { label: '关于', to: '/about' },
  { label: '友链', to: '/links' },
]

/**
 * Routes that belong to the owner only.  The archive is a "see every post at
 * once" tool for the admin, so passers-by never get an entry point for it.
 * The backend nav_links from the database still contain /archive, hence the
 * filter also applies to the configured links, not just the fallback.
 */
const ownerOnlyPaths = new Set(['/archive'])

const links = computed(() => {
  const configured = site.navLinks.length ? site.navLinks : fallback
  if (auth.isAuthenticated) return configured
  return configured.filter((link) => !ownerOnlyPaths.has(link.to))
})
const scrolled = ref(false)
/** Mobile menu state, owned by Reka Collapsible (`aria-expanded` / `aria-controls` come for free). */
const menuOpen = ref(false)

/**
 * The active tab gets a filled pill behind it. One absolutely-positioned
 * element slides between tabs instead of each tab toggling its own background,
 * which is what makes the highlight travel rather than blink.
 */
const linksEl = ref<HTMLElement | null>(null)
const pill = ref({ x: 0, w: 0, visible: false })
const pillReady = ref(false)
/**
 * Bumped every time the pill comes back from hidden. It keys the inner fill so
 * the entrance animation replays — returning to a tab the pill was already
 * parked on has no distance left to travel, and a bare cross-fade reads as "no
 * animation at all".
 */
const pillEnter = ref(0)

const pillStyle = computed(() => ({
  width: `${pill.value.w}px`,
  transform: `translateX(${pill.value.x}px)`,
  opacity: pill.value.visible ? 1 : 0,
}))

/** Reads the active link's geometry; offsetLeft is relative to the positioned row. */
function measurePill(): void {
  const host = linksEl.value
  if (!host) return
  const active = host.querySelector<HTMLElement>('.site-nav__link.is-active')
  if (!active) {
    // Pages outside the nav (a post, search) have no active tab: fade the pill
    // out but remember where it was, so coming back does not fly in from zero.
    pill.value = { ...pill.value, visible: false }
  } else {
    const wasVisible = pill.value.visible
    pill.value = { x: active.offsetLeft, w: active.offsetWidth, visible: true }
    // Every reappearance gets a fresh key, so the fill replays its entrance
    // even when the pill was already parked on this exact tab.
    if (!wasVisible) pillEnter.value += 1
  }
  // The first measurement must not animate in from x=0.
  if (!pillReady.value) window.requestAnimationFrame(() => (pillReady.value = true))
}

function isActive(path: string): boolean {
  if (path === '/') return route.path === '/'
  return route.path === path || route.path.startsWith(`${path}/`)
}

function onScroll(): void {
  scrolled.value = window.scrollY > 1
}

function goSearch(): void {
  menuOpen.value = false
  router.push('/search')
}

onMounted(() => {
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', measurePill)
  void nextTick(measurePill)
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', measurePill)
})

// Re-measure whenever the destination or the visible link set changes.
watch([() => route.path, links], () => void nextTick(measurePill), { deep: true })
</script>

<template>
  <CollapsibleRoot v-model:open="menuOpen" as="header" class="site-header">
    <nav class="site-nav" :class="{ 'is-scrolled': scrolled }" aria-label="主导航">
      <RouterLink to="/" class="site-nav__brand">
        <span class="au-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2l1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9z" />
          </svg>
        </span>
        {{ site.title }}
      </RouterLink>
      <div ref="linksEl" class="site-nav__links">
        <span
          class="site-nav__pill"
          :class="{ 'is-animated': pillReady }"
          :style="pillStyle"
          aria-hidden="true"
        >
          <!-- Keyed on pillEnter so the entrance replays every time the pill
               reappears; the outer span keeps the geometry for the slide. -->
          <span :key="pillEnter" class="site-nav__pill-fill" />
        </span>
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          class="site-nav__link"
          :class="{ 'is-active': isActive(link.to) }"
        >
          {{ link.label }}
        </RouterLink>
      </div>
      <div class="site-nav__actions">
        <ThemeToggle />
        <button class="btn btn--icon" type="button" aria-label="搜索" @click="goSearch">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-3.6-3.6" />
          </svg>
        </button>
        <CollapsibleTrigger class="site-nav__toggle btn btn--icon" aria-label="菜单">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
            <path v-if="!menuOpen" d="M4 7h16M4 12h16M4 17h16" />
            <path v-else d="M6 6l12 12M18 6L6 18" />
          </svg>
        </CollapsibleTrigger>
      </div>
    </nav>
    <CollapsibleContent class="site-nav__mobile">
      <RouterLink
        v-for="link in links"
        :key="`m-${link.to}`"
        :to="link.to"
        class="site-nav__link"
        :class="{ 'is-active': isActive(link.to) }"
        @click="menuOpen = false"
      >
        {{ link.label }}
      </RouterLink>
      <RouterLink to="/search" class="site-nav__link" @click="menuOpen = false">搜索</RouterLink>
    </CollapsibleContent>
  </CollapsibleRoot>
</template>
