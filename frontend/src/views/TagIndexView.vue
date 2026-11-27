<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { Tag } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageShell from '@/components/PageShell.vue'
import TagPill from '@/components/TagPill.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical } from '@/utils/dom'

const toast = useToastStore()
const tags = ref<Tag[]>([])
const loading = ref(true)

const sorted = computed(() => [...tags.value].sort((a, b) => (b.post_count ?? 0) - (a.post_count ?? 0)))
const maxCount = computed(() => sorted.value.reduce((max, tag) => Math.max(max, tag.post_count ?? 0), 0))

async function load(): Promise<void> {
  loading.value = true
  try {
    tags.value = await tagsApi.list()
  } catch (error) {
    toast.error(errorMessage(error, '标签加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('标签')
  setCanonical(window.location.origin + '/tags')
  void load()
})
</script>

<template>
  <PageShell width="content">
    <header class="page-head">
      <h1 class="t-title-1">标签</h1>
      <p class="t-body c-secondary">按主题浏览，共 {{ sorted.length }} 个标签。</p>
    </header>

    <div v-if="loading" class="stack stack-3">
      <AppSkeleton :rows="4" />
    </div>
    <EmptyState v-else-if="!sorted.length" title="还没有标签" description="发布文章时添加标签，它们会出现在这里。" />
    <ul v-else class="tag-index">
      <li v-for="tag in sorted" :key="tag.id" class="tag-index__item reveal">
        <TagPill :tag="tag" :count="tag.post_count" />
        <span class="tag-index__bar" aria-hidden="true">
          <span
            class="tag-index__fill"
            :style="{ width: `${maxCount ? ((tag.post_count ?? 0) / maxCount) * 100 : 0}%` }"
          />
        </span>
      </li>
    </ul>
  </PageShell>
</template>

<style scoped>
.page-head {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-5) 0 var(--s-4);
}
.tag-index {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--s-3);
  padding-bottom: var(--s-6);
}
.tag-index__item {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  padding: 14px 18px;
  border-radius: var(--r-md);
  background: var(--c-bg-alt);
}
.tag-index__bar {
  flex: 1;
  height: 4px;
  border-radius: var(--r-pill);
  background: var(--c-hairline);
  overflow: hidden;
}
.tag-index__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--c-accent);
  opacity: 0.6;
}
</style>
