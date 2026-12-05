<script setup lang="ts">
/**
 * 阅读侧固定分栏导航（原型 F）。
 *
 * 与后台的 AdminSidebar 分开：这里面向访客，导航项来自站点配置，
 * 归档 / 管理入口只对登录者可见。图标全部内联 SVG，不使用 emoji。
 */
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import ThemeToggle from '@/components/ThemeToggle.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
const auth = useAuthStore()
const route = useRoute()

/** 站点配置尚未加载时的兜底导航。 */
const fallback = [
  { label: '首页', to: '/', icon: 'M3.5 10.5 12 3.5l8.5 7M5.5 9.5V20h13V9.5M9.5 20v-6h5v6' },
  { label: '标签', to: '/tags', icon: 'M20.5 12.7l-7.8 7.8a2 2 0 01-2.8 0l-6.5-6.5a2 2 0 01-.6-1.4V5.5a2 2 0 012-2h7.1a2 2 0 011.4.6l7.2 7.2a2 2 0 010 2.4z' },
  { label: '关于', to: '/about', icon: 'M12 8.2a1.7 1.7 0 100 3.4 1.7 1.7 0 000-3.4zM12 14a5.2 5.2 0 00-5.2 5.2M17.2 19.2A5.2 5.2 0 0012 14M4 3.5h16v17H4z' },
  { label: '友链', to: '/links', icon: 'M10.5 13.5a3.5 3.5 0 005 0l2.7-2.7a3.5 3.5 0 00-5-5L11.8 7M13.5 10.5a3.5 3.5 0 00-5 0l-2.7 2.7a3.5 3.5 0 005 5l1.4-1.4' },
]

const browse = computed(() => site.navLinks.length ? site.navLinks : fallback)

const groups = computed(() => [
  {
    label: '浏览',
    items: [
      { label: '首页', to: '/', icon: 'M3.5 10.5 12 3.5l8.5 7M5.5 9.5V20h13V9.5M9.5 20v-6h5v6' },
      { label: '最近文章', to: '/', icon: 'M13.5 3.5H7a2 2 0 00-2 2v13a2 2 0 002 2h10a2 2 0 002-2V9.5zM13.5 3.5v6h5.5' },
      { label: '标签', to: '/tags', icon: 'M20.5 12.7l-7.8 7.8a2 2 0 01-2.8 0l-6.5-6.5a2 2 0 01-.6-1.4V5.5a2 2 0 012-2h7.1a2 2 0 011.4.6l7.2 7.2a2 2 0 010 2.4z' },
      ...(auth.isAuthenticated ? [{ label: '归档', to: '/archive', icon: 'M4 5.5h16v13H4zM4 9.5h16M9 9.5v9' }] : []),
      { label: '搜索', to: '/search', icon: 'M11 4a7 7 0 107 7 7 7 0 00-7-7zM20 20l-3.6-3.6' },
    ],
  },
  {
    label: '更多地盘',
    items: [
      { label: '关于', to: '/about', icon: 'M12 8.2a1.7 1.7 0 100 3.4 1.7 1.7 0 000-3.4zM12 14a5.2 5.2 0 00-5.2 5.2M4 3.5h16v17H4z' },
      { label: '友链', to: '/links', icon: 'M10.5 13.5a3.5 3.5 0 005 0l2.7-2.7a3.5 3.5 0 00-5-5L11.8 7M13.5 10.5a3.5 3.5 0 00-5 0l-2.7 2.7a3.5 3.5 0 005 5l1.4-1.4' },
      { label: 'RSS', to: '/rss.xml', icon: 'M6.5 18.5a2 2 0 110-4 2 2 0 010 4zM4.5 10a9.5 9.5 0 019.5 9.5M4.5 5a14.5 14.5 0 0114.5 14.5' },
      ...(auth.isAuthenticated ? [{ label: '管理后台', to: '/admin', icon: 'M12 8.8a3.2 3.2 0 100 6.4 3.2 3.2 0 000-6.4zM19.5 14.2a1.6 1.6 0 00.3 1.8l.1.1a1.9 1.9 0 11-2.7 2.7l-.1-.1a1.6 1.6 0 00-1.8-.3 1.6 1.6 0 00-1 1.5v.2a1.9 1.9 0 11-3.8 0v-.1a1.6 1.6 0 00-1-1.5 1.6 1.6 0 00-1.8.3l-.1.1a1.9 1.9 0 11-2.7-2.7l.1-.1a1.6 1.6 0 00.3-1.8 1.6 1.6 0 00-1.5-1H4.5a1.9 1.9 0 010-3.8h.1a1.6 1.6 0 001.5-1 1.6 1.6 0 00-.3-1.8l-.1-.1a1.9 1.9 0 112.7-2.7l.1.1a1.6 1.6 0 001.8.3h.1a1.6 1.6 0 001-1.5V4.5a1.9 1.9 0 013.8 0v.1a1.6 1.6 0 001 1.5 1.6 1.6 0 001.8-.3l.1-.1a1.9 1.9 0 112.7 2.7l-.1.1a1.6 1.6 0 00-.3 1.8v.1a1.6 1.6 0 001.5 1h.1a1.9 1.9 0 010 3.8h-.1a1.6 1.6 0 00-1.5 1z' }] : []),
    ],
  },
])

/** 归档是站长自己的浏览工具，路人即使直接输网址也会被守卫弹走，侧栏就不给入口。 */
function isVisible(to: string): boolean {
  if (to === '/archive' || to === '/admin') return auth.isAuthenticated
  return true
}

function isActive(to: string): boolean {
  if (to === '/') return route.path === '/'
  if (to === '/rss.xml') return false
  return route.path === to || route.path.startsWith(`${to}/`)
}

/** 侧栏 logo 用内联 SVG 菱形，避免任何字符图形。 */
const tagline = computed(() => site.config.subtitle || site.config.description || '记录值得写下来的事。')
</script>

<template>
  <aside class="app-sidebar" aria-label="站点导航">
    <RouterLink to="/" class="app-sidebar__brand">
      <svg class="app-sidebar__mark" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 2.5 21.5 12 12 21.5 2.5 12z" fill="none" stroke="currentColor" stroke-width="1.6" />
        <path d="M12 6.5 17.5 12 12 17.5 6.5 12z" fill="currentColor" />
      </svg>
      <span>{{ site.title }}</span>
    </RouterLink>
    <p class="app-sidebar__tagline">{{ tagline }}</p>

    <template v-for="group in groups" :key="group.label">
      <p class="app-sidebar__label">{{ group.label }}</p>
      <nav class="app-sidebar__nav">
        <RouterLink
          v-for="item in group.items"
          v-show="isVisible(item.to)"
          :key="`${group.label}-${item.label}`"
          :to="item.to"
          class="app-sidebar__link"
          :class="{ 'is-active': isActive(item.to) }"
        >
          <svg
            class="app-sidebar__icon"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.5"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path :d="item.icon" />
          </svg>
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
    </template>

    <div class="app-sidebar__foot">
      <span>{{ browse.length }} 个栏目</span>
      <ThemeToggle />
    </div>
  </aside>
</template>
