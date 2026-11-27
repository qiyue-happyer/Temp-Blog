<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView } from 'vue-router'

import AdminSidebar from '@/components/AdminSidebar.vue'
import ThemeToggle from '@/components/ThemeToggle.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const auth = useAuthStore()
const toast = useToastStore()
const collapsed = ref(false)

/** Admin shell: fixed sidebar on the left, sticky topbar on the right. */
const topbarTitle = computed(() => auth.displayName || '管理员')

function toggleSidebar(): void {
  collapsed.value = !collapsed.value
}

onMounted(() => {
  if (auth.user) return
  auth
    .refreshProfile()
    .catch(() => toast.error('登录状态已过期，请重新登录'))
})
</script>

<template>
  <div class="admin-shell" :class="{ 'is-collapsed': collapsed }">
    <AdminSidebar />
    <div class="admin-main">
      <header class="admin-topbar">
        <div class="row" style="gap: 10px">
          <button class="btn btn--icon admin-topbar__toggle" type="button" aria-label="切换侧栏" @click="toggleSidebar">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          </button>
          <span class="admin-topbar__title">{{ topbarTitle }}</span>
        </div>
        <div class="row" style="gap: 8px">
          <ThemeToggle />
          <RouterLink to="/admin/posts/new" class="btn btn--sm">写文章</RouterLink>
        </div>
      </header>
      <main class="admin-content">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin-topbar__toggle {
  display: none;
}
@media (max-width: 900px) {
  .admin-topbar__toggle {
    display: inline-flex;
  }
}
</style>
