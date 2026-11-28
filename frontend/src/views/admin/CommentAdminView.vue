<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { commentsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { CommentAdmin, CommentStatus } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppCheckbox from '@/components/AppCheckbox.vue'
import CommentStatusBadge from '@/components/CommentStatusBadge.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { formatDateTime, stripHtml } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const FILTERS: { label: string; value: CommentStatus | 'all' }[] = [
  { label: '全部', value: 'all' },
  { label: '待审核', value: 'pending' },
  { label: '已通过', value: 'approved' },
  { label: '垃圾', value: 'spam' },
]

const comments = ref<CommentAdmin[]>([])
const loading = ref(true)
const status = ref<CommentStatus | 'all'>('all')
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const selected = ref<number[]>([])
const working = ref(false)
const confirmOpen = ref(false)
const target = ref<CommentAdmin | null>(null)

const allSelected = computed(
  () => comments.value.length > 0 && selected.value.length === comments.value.length,
)

function syncFromQuery(): void {
  const raw = String(route.query.status ?? 'all')
  status.value = (['pending', 'approved', 'spam'].includes(raw) ? raw : 'all') as
    | CommentStatus
    | 'all'
  page.value = Number(route.query.page ?? 1) || 1
}

async function load(): Promise<void> {
  loading.value = true
  selected.value = []
  try {
    const data = await commentsApi.adminList({
      status: status.value,
      page: page.value,
      size: 20,
    })
    comments.value = data.items
    pages.value = data.meta.pages
    total.value = data.meta.total
  } catch (error) {
    toast.error(errorMessage(error, '评论加载失败'))
  } finally {
    loading.value = false
  }
}

function pushQuery(): void {
  const query: Record<string, string> = {}
  if (status.value !== 'all') query.status = status.value
  if (page.value > 1) query.page = String(page.value)
  void router.replace({ query })
}

function setStatus(next: CommentStatus | 'all'): void {
  status.value = next
  page.value = 1
  pushQuery()
  void load()
}

function changePage(next: number): void {
  page.value = next
  pushQuery()
  void load()
}

async function setOne(comment: CommentAdmin, next: CommentStatus): Promise<void> {
  try {
    await commentsApi.setStatus(comment.id, next)
    toast.success('已更新')
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '更新失败'))
  }
}

async function bulk(action: 'approve' | 'pending' | 'spam' | 'delete'): Promise<void> {
  if (!selected.value.length) return
  working.value = true
  try {
    await commentsApi.bulk(selected.value, action)
    toast.success('已批量处理')
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '批量处理失败'))
  } finally {
    working.value = false
  }
}

function askDelete(comment: CommentAdmin): void {
  target.value = comment
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!target.value) return
  working.value = true
  try {
    await commentsApi.remove(target.value.id)
    toast.success('已删除')
    confirmOpen.value = false
    target.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    working.value = false
  }
}

function toggleAll(): void {
  selected.value = allSelected.value ? [] : comments.value.map((comment) => comment.id)
}

function toggleOne(id: number): void {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((item) => item !== id)
    : [...selected.value, id]
}

onMounted(() => {
  applyDocumentTitle('评论')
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
        <h1 class="admin-page-title">评论</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">共 {{ total }} 条</p>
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
      <AppCheckbox
        v-if="comments.length"
        class="t-caption"
        :model-value="allSelected"
        label="全选本页"
        @update:model-value="toggleAll"
      />
    </div>

    <div v-if="selected.length" class="bulk-bar">
      <span class="t-caption">已选 {{ selected.length }} 条</span>
      <div class="row" style="gap: 14px">
        <button class="link-btn" type="button" @click="bulk('approve')">通过</button>
        <button class="link-btn" type="button" @click="bulk('spam')">标为垃圾</button>
        <button class="link-btn link-btn--danger" type="button" @click="bulk('delete')">删除</button>
      </div>
    </div>

    <AppSkeleton v-if="loading" :rows="5" />

    <EmptyState v-else-if="!comments.length" title="没有评论" description="还没有匹配的评论。" />

    <div v-else class="comment-list">
      <article v-for="comment in comments" :key="comment.id" class="comment-row">
        <div class="comment-row__head">
          <div class="row" style="gap: 8px">
            <AppCheckbox
              :model-value="selected.includes(comment.id)"
              :aria-label="`选择 ${comment.author_name} 的评论`"
              @update:model-value="toggleOne(comment.id)"
            />
            <strong class="comment-row__author">{{ comment.author_name }}</strong>
          </div>
          <CommentStatusBadge :status="comment.status" />
        </div>
        <p class="comment-row__content">{{ stripHtml(comment.content, 400) }}</p>
        <div class="comment-row__meta">
          <span class="t-caption c-tertiary">
            {{ comment.post_title || '未知文章' }} · {{ formatDateTime(comment.created_at) }}
            <template v-if="comment.email"> · {{ comment.email }}</template>
            <template v-if="comment.ip"> · {{ comment.ip }}</template>
          </span>
          <div class="data-table__actions">
            <button
              v-if="comment.status !== 'approved'"
              class="link-btn"
              type="button"
              @click="setOne(comment, 'approved')"
            >
              通过
            </button>
            <button
              v-if="comment.status !== 'spam'"
              class="link-btn"
              type="button"
              @click="setOne(comment, 'spam')"
            >
              垃圾
            </button>
            <a
              v-if="comment.post_slug"
              class="link-btn"
              :href="`/posts/${comment.post_slug}#comments`"
              target="_blank"
            >
              查看
            </a>
            <button class="link-btn link-btn--danger" type="button" @click="askDelete(comment)">
              删除
            </button>
          </div>
        </div>
      </article>
    </div>

    <Pagination v-if="pages > 1" :page="page" :pages="pages" :total="total" @update:page="changePage" />

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除评论"
      :message="`确定删除 ${target?.author_name ?? ''} 的这条评论吗？`"
      confirm-label="删除"
      :loading="working"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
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
.bulk-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 12px;
  margin-bottom: 10px;
  border-radius: var(--r-sm);
  background: var(--c-bg-alt);
}
.comment-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.comment-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px 18px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
}
.comment-row__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.comment-row__author {
  font-size: 13px;
  font-weight: 700;
}
.comment-row__content {
  font-size: 13px;
  line-height: 1.6;
  color: var(--c-ink-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}
.comment-row__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
