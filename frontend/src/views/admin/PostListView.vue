<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { postsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { PostListItem, PostStatus } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppCheckbox from '@/components/AppCheckbox.vue'
import CommentStatusBadge from '@/components/CommentStatusBadge.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { formatDateTime, formatNumber } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const FILTERS: { label: string; value: PostStatus | 'all' }[] = [
  { label: '全部', value: 'all' },
  { label: '已发布', value: 'published' },
  { label: '草稿', value: 'draft' },
  { label: '定时', value: 'scheduled' },
]

const posts = ref<PostListItem[]>([])
const loading = ref(true)
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const status = ref<PostStatus | 'all'>('all')
const keyword = ref('')
const selected = ref<number[]>([])
const confirmOpen = ref(false)
const confirmTarget = ref<PostListItem | null>(null)
const working = ref(false)

const allSelected = computed(
  () => posts.value.length > 0 && selected.value.length === posts.value.length,
)

function syncFromQuery(): void {
  const raw = String(route.query.status ?? 'all')
  status.value = (['published', 'draft', 'scheduled'].includes(raw) ? raw : 'all') as PostStatus | 'all'
  keyword.value = String(route.query.q ?? '')
  page.value = Number(route.query.page ?? 1) || 1
}

async function load(): Promise<void> {
  loading.value = true
  selected.value = []
  try {
    const data = await postsApi.list({
      status: status.value,
      q: keyword.value || undefined,
      page: page.value,
      size: 20,
    })
    posts.value = data.items
    pages.value = data.meta.pages
    total.value = data.meta.total
  } catch (error) {
    toast.error(errorMessage(error, '文章列表加载失败'))
  } finally {
    loading.value = false
  }
}

function pushQuery(): void {
  const query: Record<string, string> = {}
  if (status.value !== 'all') query.status = status.value
  if (keyword.value.trim()) query.q = keyword.value.trim()
  if (page.value > 1) query.page = String(page.value)
  void router.replace({ query })
}

function setStatus(next: PostStatus | 'all'): void {
  status.value = next
  page.value = 1
  pushQuery()
  void load()
}

function changePage(target: number): void {
  page.value = target
  pushQuery()
  void load()
}

function toggleAll(): void {
  selected.value = allSelected.value ? [] : posts.value.map((post) => post.id)
}

function toggleOne(id: number): void {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((item) => item !== id)
    : [...selected.value, id]
}

function askDelete(post: PostListItem): void {
  confirmTarget.value = post
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!confirmTarget.value) return
  working.value = true
  try {
    await postsApi.remove(confirmTarget.value.id)
    toast.success('已移入回收站')
    confirmOpen.value = false
    confirmTarget.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    working.value = false
  }
}

async function bulkTrash(): Promise<void> {
  if (!selected.value.length) return
  working.value = true
  try {
    await Promise.all(selected.value.map((id) => postsApi.remove(id)))
    toast.success(`已移入回收站 ${selected.value.length} 篇`)
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '批量删除失败'))
  } finally {
    working.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('文章')
  syncFromQuery()
  void load()
})

watch(
  () => route.query,
  () => {
    syncFromQuery()
    void load()
  },
)
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">文章</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">共 {{ total }} 篇（含草稿与定时）</p>
      </div>
      <div class="row" style="gap: 8px">
        <RouterLink to="/admin/posts/trash" class="btn btn--ghost btn--sm">回收站</RouterLink>
        <RouterLink to="/admin/posts/new" class="btn btn--sm">写文章</RouterLink>
      </div>
    </header>

    <div class="filter-bar">
      <div class="row wrap" style="gap: 6px">
        <button
          v-for="filter in FILTERS"
          :key="filter.value"
          class="filter-chip"
          :class="{ 'is-active': status === filter.value }"
          type="button"
          @click="setStatus(filter.value)"
        >
          {{ filter.label }}
        </button>
      </div>
      <form class="filter-search" @submit.prevent="page = 1; pushQuery(); load()">
        <input v-model="keyword" class="input" type="search" placeholder="搜索标题…" aria-label="搜索标题" />
      </form>
    </div>

    <div v-if="selected.length" class="bulk-bar">
      <span class="t-caption">已选 {{ selected.length }} 篇</span>
      <button class="link-btn link-btn--danger" type="button" @click="bulkTrash">移入回收站</button>
    </div>

    <AppSkeleton v-if="loading" :rows="6" />

    <EmptyState v-else-if="!posts.length" title="没有文章" description="换个筛选条件，或者写下第一篇。">
      <RouterLink to="/admin/posts/new" class="btn btn--sm">写文章</RouterLink>
    </EmptyState>

    <div v-else class="admin-panel">
      <table class="data-table">
        <thead>
          <tr>
            <th style="width: 36px">
              <AppCheckbox
                :model-value="allSelected"
                aria-label="全选"
                @update:model-value="toggleAll"
              />
            </th>
            <th>标题</th>
            <th style="width: 88px">状态</th>
            <th style="width: 110px">发布时间</th>
            <th style="width: 74px">阅读</th>
            <th style="width: 120px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="post in posts" :key="post.id">
            <td>
              <AppCheckbox
                :model-value="selected.includes(post.id)"
                :aria-label="`选择 ${post.title}`"
                @update:model-value="toggleOne(post.id)"
              />
            </td>
            <td>
              <div class="data-cell">
                <RouterLink :to="`/admin/posts/${post.id}/edit`" class="data-table__title">
                  <span v-if="post.is_pinned" title="置顶">📌 </span>{{ post.title }}
                </RouterLink>
                <span class="t-caption c-tertiary">/{{ post.slug }}</span>
              </div>
            </td>
            <td><CommentStatusBadge :status="post.status" /></td>
            <td class="t-caption c-tertiary">{{ formatDateTime(post.published_at) }}</td>
            <td class="t-caption c-tertiary">{{ formatNumber(post.view_count) }}</td>
            <td>
              <div class="data-table__actions">
                <RouterLink :to="`/posts/${post.slug}`" class="link-btn" target="_blank">预览</RouterLink>
                <RouterLink :to="`/admin/posts/${post.id}/edit`" class="link-btn">编辑</RouterLink>
                <button class="link-btn link-btn--danger" type="button" @click="askDelete(post)">删除</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <Pagination v-if="pages > 1" :page="page" :pages="pages" :total="total" @update:page="changePage" />

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="移入回收站"
      :message="`「${confirmTarget?.title ?? ''}」将移入回收站，之后可以恢复。`"
      confirm-label="移入回收站"
      :loading="working"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.filter-chip {
  height: 28px;
  padding: 0 12px;
  border-radius: var(--r-pill);
  font-size: 13px;
  font-weight: 400;
  color: var(--c-ink-secondary);
  background: var(--c-surface);
  transition: background var(--d-fast) var(--ease), color var(--d-fast) var(--ease);
}
.filter-chip:hover {
  color: var(--c-ink);
}
.filter-chip.is-active {
  background: var(--c-ink);
  color: var(--c-bg);
}
.filter-search .input {
  height: 32px;
  width: 200px;
  font-size: 13px;
}
.bulk-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 12px;
  margin-bottom: 10px;
  border-radius: var(--r-sm);
  background: var(--c-bg-alt);
}
.data-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
</style>
