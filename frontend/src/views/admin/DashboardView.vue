<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { commentsApi, postsApi, tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { CommentAdmin, PostListItem } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import CommentStatusBadge from '@/components/CommentStatusBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { formatDateTime, fromNow } from '@/utils/format'

const auth = useAuthStore()
const site = useSiteStore()
const toast = useToastStore()

const loading = ref(true)
const published = ref(0)
const drafts = ref(0)
const scheduled = ref(0)
const pendingComments = ref(0)
const tagCount = ref(0)
const recent = ref<PostListItem[]>([])
const pending = ref<CommentAdmin[]>([])

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '早上好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const cards = computed(() => [
  { label: '已发布', value: published.value, to: '/admin/posts?status=published' },
  { label: '草稿', value: drafts.value, to: '/admin/posts?status=draft' },
  { label: '定时', value: scheduled.value, to: '/admin/posts?status=scheduled' },
  { label: '待审评论', value: pendingComments.value, to: '/admin/comments?status=pending' },
])

async function load(): Promise<void> {
  loading.value = true
  try {
    const [pub, draft, sched, commentPage, tags] = await Promise.all([
      postsApi.list({ status: 'published', page: 1, size: 5 }),
      postsApi.list({ status: 'draft', page: 1, size: 1 }),
      postsApi.list({ status: 'scheduled', page: 1, size: 1 }),
      commentsApi.adminList({ status: 'pending', page: 1, size: 5 }),
      tagsApi.list(),
    ])
    published.value = pub.meta.total
    drafts.value = draft.meta.total
    scheduled.value = sched.meta.total
    pendingComments.value = commentPage.meta.total
    pending.value = commentPage.items
    recent.value = pub.items
    tagCount.value = tags.length
  } catch (error) {
    toast.error(errorMessage(error, '概览加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('概览')
  void load()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">{{ greeting }}，{{ auth.displayName }}</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">
          {{ site.title }} · 站点当前{{ site.isPublicRead ? '对外公开' : '处于私有模式' }}
        </p>
      </div>
      <RouterLink to="/admin/posts/new" class="btn btn--sm">写文章</RouterLink>
    </header>

    <AppSkeleton v-if="loading" :rows="4" />

    <template v-else>
      <div class="stat-grid">
        <RouterLink v-for="card in cards" :key="card.label" :to="card.to" class="stat-card">
          <span class="stat-card__label">{{ card.label }}</span>
          <strong class="stat-card__value">{{ card.value }}</strong>
        </RouterLink>
        <RouterLink to="/admin/tags" class="stat-card">
          <span class="stat-card__label">标签</span>
          <strong class="stat-card__value">{{ tagCount }}</strong>
        </RouterLink>
      </div>

      <div class="dash-grid">
        <section class="admin-panel">
          <header class="admin-panel__head">
            <h2>最近发布</h2>
            <RouterLink to="/admin/posts" class="link-btn">全部文章</RouterLink>
          </header>
          <div class="admin-panel__body">
            <p v-if="!recent.length" class="t-caption c-tertiary">还没有已发布的文章。</p>
            <ul v-else class="dash-list">
              <li v-for="post in recent" :key="post.id" class="dash-list__item">
                <RouterLink :to="`/admin/posts/${post.id}/edit`" class="dash-list__title">
                  {{ post.title }}
                </RouterLink>
                <span class="t-caption c-tertiary">{{ formatDateTime(post.published_at) }}</span>
              </li>
            </ul>
          </div>
        </section>

        <section class="admin-panel">
          <header class="admin-panel__head">
            <h2>待审核评论</h2>
            <RouterLink to="/admin/comments" class="link-btn">去审核</RouterLink>
          </header>
          <div class="admin-panel__body">
            <p v-if="!pending.length" class="t-caption c-tertiary">没有待审核的评论。</p>
            <ul v-else class="dash-list">
              <li v-for="comment in pending" :key="comment.id" class="dash-list__item">
                <div class="dash-list__row">
                  <span class="dash-list__title">{{ comment.author_name }}</span>
                  <CommentStatusBadge :status="comment.status" />
                </div>
                <p class="t-caption c-secondary dash-list__snippet">
                  {{ comment.content.replace(/<[^>]+>/g, '') }}
                </p>
                <span class="t-caption c-tertiary">
                  {{ comment.post_title || '未知文章' }} · {{ fromNow(comment.created_at) }}
                </span>
              </li>
            </ul>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: var(--s-3);
}
.stat-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
  color: var(--c-ink);
  transition: transform var(--d-fast) var(--ease);
}
.stat-card:hover {
  transform: translateY(-2px);
  color: var(--c-ink);
}
.stat-card__label {
  font-size: 12px;
  color: var(--c-ink-muted);
}
.stat-card__value {
  font-size: 26px;
  font-weight: 600;
  letter-spacing: -0.01em;
}
.dash-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.dash-list {
  display: flex;
  flex-direction: column;
}
.dash-list__item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 0;
  border-bottom: 1px solid var(--c-hairline);
}
.dash-list__item:last-child {
  border-bottom: none;
}
.dash-list__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.dash-list__title {
  font-size: 13px;
  font-weight: 500;
  color: var(--c-ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dash-list__snippet {
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
@media (max-width: 900px) {
  .dash-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
