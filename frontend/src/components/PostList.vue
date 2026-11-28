<script setup lang="ts">
import type { PostListItem } from '@/api/types'
import AppSkeleton from './AppSkeleton.vue'
import EmptyState from './EmptyState.vue'
import PostCard from './PostCard.vue'
import PostCardRow from './PostCardRow.vue'

/**
 * layout="stack"   – large vertical cards (post detail-ish, plan 6.5 list spec)
 * layout="row"     – horizontal compact cards (left thumb, right text)
 */
withDefaults(
  defineProps<{
    posts: PostListItem[]
    loading?: boolean
    emptyTitle?: string
    emptyDescription?: string
    layout?: 'stack' | 'row'
  }>(),
  {
    loading: false,
    emptyTitle: '还没有文章',
    emptyDescription: '第一篇正在路上。',
    layout: 'stack',
  },
)
</script>

<template>
  <div v-if="loading" class="stack stack-3">
    <div v-for="index in 3" :key="index" class="post-card">
      <AppSkeleton :rows="3" />
    </div>
  </div>
  <EmptyState
    v-else-if="posts.length === 0"
    :title="emptyTitle"
    :description="emptyDescription"
  />
  <div v-else-if="layout === 'row'" class="stack stack-2">
    <PostCardRow v-for="post in posts" :key="post.id" :post="post" class="reveal" />
  </div>
  <div v-else class="stack stack-2">
    <PostCard v-for="post in posts" :key="post.id" :post="post" class="reveal" />
  </div>
</template>
