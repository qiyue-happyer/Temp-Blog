<script setup lang="ts">
import { CollapsibleContent, CollapsibleRoot, CollapsibleTrigger } from 'reka-ui'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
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

const links = computed(() => (site.navLinks.length ? site.navLinks : fallback))
const scrolled = ref(false)
/** Mobile menu state, owned by Reka Collapsible (`aria-expanded` / `aria-controls` come for free). */
const menuOpen = ref(false)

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
})

onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))
</script>

<template>
  <CollapsibleRoot v-model:open="menuOpen" as="header" class="site-header">
    <nav class="site-nav" :class="{ 'is-scrolled': scrolled }" aria-label="主导航">
      <RouterLink to="/" class="site-nav__brand">{{ site.title }}</RouterLink>
      <div class="site-nav__links">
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
