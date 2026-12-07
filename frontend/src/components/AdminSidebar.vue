<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const site = useSiteStore()
const toast = useToastStore()

const NAV = [
  { group: '内容', items: [
    { label: '概览', to: '/admin', icon: 'M3.4 3.4h7.2v7.2H3.4zM13.4 3.4h7.2v7.2h-7.2zM3.4 13.4h7.2v7.2H3.4zM13.4 13.4h7.2v7.2h-7.2z', exact: true },
    { label: '文章', to: '/admin/posts', icon: 'M13.4 3.4H7a2 2 0 00-2 2v13.2a2 2 0 002 2h10a2 2 0 002-2V9.4z M13.4 3.4v6h5.6' },
    { label: '回收站', to: '/admin/posts/trash', icon: 'M4 6.6h16 M9.4 6.6V4.4h5.2v2.2 M6.4 6.6l.9 12.2a1.8 1.8 0 001.8 1.7h5.8a1.8 1.8 0 001.8-1.7l.9-12.2' },
    { label: '评论', to: '/admin/comments', icon: 'M20.4 12.6a7.6 7.6 0 01-8.2 7.6 8.6 8.6 0 01-3.2-.7L4 20.8l1.3-4.4a7.6 7.6 0 1115.1-3.8z' },
    { label: '媒体库', to: '/admin/media', icon: 'M3.4 5h17.2v14H3.4z M9 10.4a1.6 1.6 0 100.1 0' },
    { label: '网盘', to: '/admin/drive', icon: 'M7.4 17.4h10.4a3.8 3.8 0 00.6-7.6 5.6 5.6 0 00-10.9-1.4 4.6 4.6 0 00-.1 9z M12 10.6v6.2 M9.6 13l2.4-2.4 2.4 2.4' },
  ] },
  { group: '站点', items: [
    { label: '标签', to: '/admin/tags', icon: 'M20.2 12.6l-7.6 7.6a2 2 0 01-2.8 0l-6.4-6.4a2 2 0 01-.6-1.4V5.4a2 2 0 012-2h7a2 2 0 011.4.6l7 7a2 2 0 010 2.6z' },
    { label: '友链', to: '/admin/links', icon: 'M10.6 13.4a3.6 3.6 0 005.1 0l2.8-2.8a3.6 3.6 0 10-5.1-5.1L11.9 7 M13.4 10.6a3.6 3.6 0 00-5.1 0l-2.8 2.8a3.6 3.6 0 105.1 5.1L12.1 17' },
    { label: '统计', to: '/admin/analytics', icon: 'M4.4 19.6V10.4 M9.6 19.6V4.4 M14.8 19.6v-6.2 M20 19.6V7.4' },
    { label: '备份', to: '/admin/backup', icon: 'M12 3.4v11.2 M8.4 11l3.6 3.6 3.6-3.6 M4.6 16.6v1.8a2 2 0 002 2h10.8a2 2 0 002-2v-1.8' },
    { label: '设置', to: '/admin/settings', icon: 'M12 8.9a3.1 3.1 0 100 6.2 3.1 3.1 0 000-6.2z M19.4 14.2a1.6 1.6 0 00.3 1.8l.1.1a1.9 1.9 0 11-2.7 2.7l-.1-.1a1.6 1.6 0 00-1.8-.3 1.6 1.6 0 00-1 1.5v.2a1.9 1.9 0 11-3.8 0v-.1a1.6 1.6 0 00-1-1.5 1.6 1.6 0 00-1.8.3l-.1.1a1.9 1.9 0 11-2.7-2.7l.1-.1a1.6 1.6 0 00.3-1.8 1.6 1.6 0 00-1.5-1H3.4a1.9 1.9 0 110-3.8h.1a1.6 1.6 0 001.5-1 1.6 1.6 0 00-.3-1.8l-.1-.1a1.9 1.9 0 112.7-2.7l.1.1a1.6 1.6 0 001.8.3h.1a1.6 1.6 0 001-1.5V3.4a1.9 1.9 0 113.8 0v.1a1.6 1.6 0 001 1.5 1.6 1.6 0 001.8-.3l.1-.1a1.9 1.9 0 112.7 2.7l-.1.1a1.6 1.6 0 00-.3 1.8v.1a1.6 1.6 0 001.5 1h.2a1.9 1.9 0 110 3.8h-.1a1.6 1.6 0 00-1.5 1z' },
  ] },
]

function isActive(item: { to: string; exact?: boolean }): boolean {
  if (item.exact) return route.path === item.to
  return route.path === item.to || route.path.startsWith(`${item.to}/`)
}

async function signOut(): Promise<void> {
  await auth.logout()
  toast.success('已退出登录')
  router.replace('/login')
}

const siteTitle = computed(() => site.title)
</script>

<template>
  <aside class="admin-sidebar">
    <RouterLink to="/admin" class="admin-sidebar__brand">
      <span>{{ siteTitle }} · 后台</span>
    </RouterLink>

    <template v-for="group in NAV" :key="group.group">
      <p class="admin-sidebar__group">{{ group.group }}</p>
      <RouterLink
        v-for="item in group.items"
        :key="item.to"
        :to="item.to"
        class="admin-nav-item"
        :class="{ 'is-active': isActive(item) }"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path :d="item.icon" />
        </svg>
        <span>{{ item.label }}</span>
      </RouterLink>
    </template>

    <div class="admin-sidebar__foot">
      <RouterLink to="/" class="admin-nav-item" target="_blank">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M14 4.6h5.4V10 M19 5L11.4 12.6 M18 14v4.4a2 2 0 01-2 2H5.6a2 2 0 01-2-2V7.6a2 2 0 012-2H10" />
        </svg>
        <span>查看站点</span>
      </RouterLink>
      <button type="button" class="admin-nav-item" @click="signOut">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M9.4 20H6.6a2 2 0 01-2-2V6a2 2 0 012-2h2.8 M15.6 16.4L20 12l-4.4-4.4 M20 12H9.4" />
        </svg>
        <span>退出登录</span>
      </button>
    </div>
  </aside>
</template>
