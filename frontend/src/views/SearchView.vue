<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { searchApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { SearchResponse } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageShell from '@/components/PageShell.vue'
import TagPill from '@/components/TagPill.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical } from '@/utils/dom'
import { formatDate } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const term = ref(String(route.query.q ?? ''))
const result = ref<SearchResponse | null>(null)
const loading = ref(false)
const searched = ref(false)

let debounce: number | undefined

const hits = computed(() => result.value?.items ?? [])

async function run(query: string): Promise<void> {
  const keyword = query.trim()
  if (!keyword) {
    result.value = null
    searched.value = false
    return
  }
  loading.value = true
  try {
    result.value = await searchApi.search({ q: keyword, limit: 30 })
    searched.value = true
    applyDocumentTitle(`搜索：${keyword}`)
  } catch (error) {
    toast.error(errorMessage(error, '搜索失败'))
  } finally {
    loading.value = false
  }
}

function onInput(): void {
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => {
    void router.replace({ query: term.value ? { q: term.value } : {} })
    void run(term.value)
  }, 260)
}

onMounted(() => {
  applyDocumentTitle('搜索')
  setCanonical(window.location.origin + '/search')
  if (term.value) void run(term.value)
})

watch(
  () => route.query.q,
  (value) => {
    const next = String(value ?? '')
    if (next !== term.value) {
      term.value = next
      void run(next)
    }
  },
)
</script>

<template>
  <PageShell width="content">
    <header class="page-head">
      <h1 class="t-title-1">搜索</h1>
      <p class="t-body c-secondary">全文检索标题、摘要与正文。</p>
    </header>

    <div class="search-box">
      <svg class="search-box__icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="M20 20l-3.6-3.6" />
      </svg>
      <input
        v-model="term"
        class="search-box__input"
        type="search"
        placeholder="输入关键词，例如 Markdown、排版、Vue…"
        aria-label="搜索关键词"
        @input="onInput"
      />
    </div>

    <p v-if="result" class="search-meta t-caption c-tertiary">
      找到 {{ result.total }} 条结果，用时 {{ result.took_ms }} 毫秒
    </p>

    <div v-if="loading" class="stack stack-3" style="margin-top: var(--s-4)">
      <AppSkeleton :rows="3" />
    </div>
    <EmptyState
      v-else-if="searched && !hits.length"
      title="没有找到相关文章"
      description="换个关键词试试，或浏览归档。"
      action-label="查看归档"
      action-to="/archive"
    />
    <ol v-else-if="hits.length" class="search-results">
      <li v-for="hit in hits" :key="hit.id">
        <RouterLink :to="`/posts/${hit.slug}`" class="search-result">
          <h2 class="search-result__title">{{ hit.title }}</h2>
          <!-- snippet comes from the server with only <mark> allowed -->
          <p class="search-result__snippet" v-html="hit.snippet" />
          <div class="row wrap" style="gap: 6px">
            <time class="t-caption c-tertiary" :datetime="hit.published_at ?? ''">
              {{ formatDate(hit.published_at) }}
            </time>
            <TagPill v-for="tag in hit.tags" :key="tag.id" :tag="tag" />
          </div>
        </RouterLink>
      </li>
    </ol>
  </PageShell>
</template>

<style scoped>
.page-head {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-5) 0 var(--s-3);
}
.search-meta {
  margin: var(--s-2) 0 var(--s-3);
}
.search-results {
  display: flex;
  flex-direction: column;
  margin-top: var(--s-4);
}
</style>
