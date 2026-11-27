<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { feedApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { ArchiveYear } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageShell from '@/components/PageShell.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical } from '@/utils/dom'
import { formatDate } from '@/utils/format'

const toast = useToastStore()
const groups = ref<ArchiveYear[]>([])
const loading = ref(true)

const total = computed(() =>
  groups.value.reduce(
    (sum, group) => sum + group.months.reduce((inner, month) => inner + month.count, 0),
    0,
  ),
)

async function load(): Promise<void> {
  loading.value = true
  try {
    groups.value = await feedApi.archives()
  } catch (error) {
    toast.error(errorMessage(error, '归档加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('归档')
  setCanonical(window.location.origin + '/archive')
  void load()
})
</script>

<template>
  <PageShell width="narrow">
    <header class="page-head">
      <h1 class="t-title-1">归档</h1>
      <p class="t-body c-secondary">按时间倒序，共 {{ total }} 篇。</p>
    </header>

    <div v-if="loading" class="stack stack-3">
      <AppSkeleton :rows="6" />
    </div>
    <EmptyState v-else-if="!groups.length" title="还没有文章" description="发布之后，这里会自动按年月归集。" />
    <div v-else class="stack stack-4 archive">
      <section v-for="group in groups" :key="group.year" class="archive__year reveal">
        <header class="archive__head">
          <h2 class="t-title-2">{{ group.year }}</h2>
        </header>
        <div v-for="month in group.months" :key="month.month" class="archive__month">
          <p class="archive__month-label t-caption c-tertiary">
            {{ group.year }} 年 {{ month.month }} 月 · {{ month.count }} 篇
          </p>
          <ul class="archive__list">
            <li v-for="post in month.posts" :key="post.id">
              <RouterLink :to="`/posts/${post.slug}`" class="archive__link">
                <span class="archive__title">{{ post.title }}</span>
                <time class="t-caption c-tertiary" :datetime="post.published_at">
                  {{ formatDate(post.published_at, 'M月D日') }}
                </time>
              </RouterLink>
            </li>
          </ul>
        </div>
      </section>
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
.archive__head {
  padding-bottom: var(--s-2);
  border-bottom: 1px solid var(--c-hairline);
}
.archive__month {
  margin-top: var(--s-3);
}
.archive__month-label {
  margin-bottom: 4px;
}
.archive__list {
  display: flex;
  flex-direction: column;
}
.archive__link {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-2);
  padding: 10px 6px;
  color: var(--c-ink);
  border-radius: var(--r-sm);
  transition: background var(--d-fast) var(--ease);
}
.archive__link:hover {
  background: var(--c-bg-alt);
  color: var(--c-ink);
}
.archive__title {
  font-size: 15px;
}
</style>
