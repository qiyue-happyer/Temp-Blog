<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { postsApi, tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { PostListItem, Tag } from '@/api/types'
import Pagination from '@/components/Pagination.vue'
import PageShell from '@/components/PageShell.vue'
import PostList from '@/components/PostList.vue'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical, setMeta } from '@/utils/dom'

const route = useRoute()
const site = useSiteStore()
const toast = useToastStore()

const slug = computed(() => String(route.params.slug ?? ''))
const tag = ref<Tag | null>(null)
const posts = ref<PostListItem[]>([])
const loading = ref(true)
const notFound = ref(false)
const page = ref(1)
const pages = ref(1)
const total = ref(0)

async function load(target = 1): Promise<void> {
  loading.value = true
  notFound.value = false
  try {
    const all = await tagsApi.list()
    tag.value = all.find((item) => item.slug === slug.value) ?? null
    if (!tag.value) {
      notFound.value = true
      return
    }
    const data = await postsApi.list({ tag: slug.value, page: target, size: site.config.posts_per_page || 8 })
    posts.value = data.items
    page.value = data.meta.page
    pages.value = data.meta.pages
    total.value = data.meta.total
    applyDocumentTitle(`标签：${tag.value.name}`)
    setMeta('description', `标签「${tag.value.name}」下的 ${data.meta.total} 篇文章`)
    setCanonical(`${window.location.origin}/tags/${slug.value}`)
  } catch (error) {
    toast.error(errorMessage(error, '标签加载失败'))
  } finally {
    loading.value = false
  }
}

function changePage(target: number): void {
  void load(target).then(() => window.scrollTo({ top: 0, behavior: 'smooth' }))
}

onMounted(() => void load(1))
watch(slug, () => void load(1))
</script>

<template>
  <PageShell width="narrow">
    <header class="page-head">
      <RouterLink to="/tags" class="t-caption c-tertiary">← 全部标签</RouterLink>
      <h1 class="t-title-1">{{ tag?.name ?? slug }}</h1>
      <p class="t-body c-secondary">共 {{ total }} 篇文章</p>
    </header>

    <PostList
      :posts="posts"
      :loading="loading"
      :empty-title="notFound ? '标签不存在' : '这个标签下还没有文章'"
    />
    <Pagination v-if="pages > 1" :page="page" :pages="pages" :total="total" @update:page="changePage" />
  </PageShell>
</template>

<style scoped>
.page-head {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-5) 0 var(--s-4);
}
</style>
