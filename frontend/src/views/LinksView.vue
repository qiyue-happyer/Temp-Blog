<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { siteApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { FriendLink } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageShell from '@/components/PageShell.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical } from '@/utils/dom'

const toast = useToastStore()
const links = ref<FriendLink[]>([])
const loading = ref(true)

onMounted(async () => {
  applyDocumentTitle('友链')
  setCanonical(window.location.origin + '/links')
  try {
    links.value = await siteApi.links()
  } catch (error) {
    toast.error(errorMessage(error, '友链加载失败'))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <PageShell width="content">
    <header class="page-head">
      <h1 class="t-title-1">友链</h1>
      <p class="t-body c-secondary">一些我常读的站点与朋友。</p>
    </header>

    <div v-if="loading" class="link-grid">
      <div v-for="index in 4" :key="index" class="link-card"><AppSkeleton :rows="2" /></div>
    </div>
    <EmptyState v-else-if="!links.length" title="还没有添加友链" description="在后台「友链」里添加第一个。" />
    <div v-else class="link-grid">
      <a
        v-for="link in links"
        :key="link.id"
        class="link-card reveal"
        :href="link.url"
        target="_blank"
        rel="noopener noreferrer"
      >
        <img v-if="link.avatar" class="link-card__avatar" :src="link.avatar" :alt="link.name" loading="lazy" />
        <div v-else class="link-card__avatar link-card__avatar--fallback" aria-hidden="true">
          {{ link.name.slice(0, 1) }}
        </div>
        <div class="link-card__body">
          <p class="link-card__name">{{ link.name }}</p>
          <p v-if="link.description" class="t-caption c-secondary link-card__desc">{{ link.description }}</p>
          <p class="t-caption c-tertiary link-card__url">{{ link.url }}</p>
        </div>
      </a>
    </div>
  </PageShell>
</template>

<style scoped>
.page-head {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-5) 0 var(--s-4);
}
.link-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: var(--s-3);
  padding-bottom: var(--s-6);
}
.link-card {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  padding: 20px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
  color: var(--c-ink);
  transition: transform var(--d-base) var(--ease-out), box-shadow var(--d-base) var(--ease-out);
}
.link-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-hover);
  color: var(--c-ink);
}
.link-card__avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
}
.link-card__avatar--fallback {
  display: grid;
  place-items: center;
  background: var(--c-bg-alt);
  color: var(--c-accent);
  font-weight: 600;
}
.link-card__body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.link-card__name {
  font-weight: 600;
}
.link-card__desc {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.link-card__url {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
