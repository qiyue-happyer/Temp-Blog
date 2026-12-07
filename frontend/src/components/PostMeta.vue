<script setup lang="ts">
import { formatDate, formatNumber, readingLabel } from '@/utils/format'

withDefaults(
  defineProps<{
    publishedAt?: string | null
    readingMin?: number
    viewCount?: number
    likeCount?: number
    commentCount?: number
    showViews?: boolean
    showLikes?: boolean
  }>(),
  {
    publishedAt: null,
    readingMin: 1,
    viewCount: 0,
    likeCount: 0,
    commentCount: 0,
    showViews: false,
    showLikes: false,
  },
)
</script>

<template>
  <div class="post-meta">
    <time v-if="publishedAt" :datetime="publishedAt">{{ formatDate(publishedAt) }}</time>
    <span v-else>草稿</span>
    <span class="post-meta__sep">{{ readingLabel(readingMin) }}</span>
    <span v-if="showViews" class="post-meta__sep">{{ formatNumber(viewCount) }} 次阅读</span>
    <span v-if="showLikes && likeCount > 0" class="post-meta__sep">
      {{ formatNumber(likeCount) }} 喜欢
    </span>
    <span v-if="commentCount > 0" class="post-meta__sep">{{ commentCount }} 条评论</span>
  </div>
</template>
