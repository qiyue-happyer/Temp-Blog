<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { siteApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { AboutContent } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import EmptyState from '@/components/EmptyState.vue'
import MarkdownBody from '@/components/MarkdownBody.vue'
import PageShell from '@/components/PageShell.vue'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical, setMeta } from '@/utils/dom'

const site = useSiteStore()
const toast = useToastStore()
const about = ref<AboutContent | null>(null)
const loading = ref(true)

onMounted(async () => {
  applyDocumentTitle('关于')
  setCanonical(window.location.origin + '/about')
  try {
    about.value = await siteApi.about()
    setMeta('description', site.config.description)
  } catch (error) {
    toast.error(errorMessage(error, '关于页加载失败'))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <PageShell width="narrow">
    <header class="page-head">
      <img v-if="site.config.avatar" class="about-avatar" :src="site.config.avatar" :alt="site.config.author || site.title" />
      <h1 class="t-title-1">{{ site.config.author || site.title }}</h1>
      <p v-if="site.config.subtitle" class="t-callout c-secondary">{{ site.config.subtitle }}</p>
    </header>

    <div v-if="loading" class="stack stack-3">
      <AppSkeleton :rows="6" />
    </div>
    <EmptyState
      v-else-if="!about?.content_html"
      title="还没有填写关于页"
      description="登录后台，在「设置 → 关于页」里写下自我介绍。"
    />
    <MarkdownBody v-else :html="about.content_html" />
  </PageShell>
</template>

<style scoped>
.page-head {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--s-1);
  text-align: center;
  padding: var(--s-5) 0 var(--s-4);
}
.about-avatar {
  width: 84px;
  height: 84px;
  border-radius: 50%;
  object-fit: cover;
  margin-bottom: var(--s-2);
}
</style>
