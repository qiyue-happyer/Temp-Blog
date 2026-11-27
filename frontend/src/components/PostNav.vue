<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { AdjacentPosts } from '@/api/types'

const props = defineProps<{ adjacent: AdjacentPosts | null }>()

const hasPrev = () => Boolean(props.adjacent?.prev)
const hasNext = () => Boolean(props.adjacent?.next)
</script>

<template>
  <nav v-if="adjacent && (hasPrev() || hasNext())" class="post-nav" aria-label="相邻文章">
    <RouterLink
      v-if="adjacent.prev"
      class="post-nav__item"
      :to="`/posts/${adjacent.prev.slug}`"
    >
      <span class="post-nav__label">← 上一篇</span>
      <span class="post-nav__title">{{ adjacent.prev.title }}</span>
    </RouterLink>
    <span v-else />
    <RouterLink
      v-if="adjacent.next"
      class="post-nav__item post-nav__item--next"
      :to="`/posts/${adjacent.next.slug}`"
    >
      <span class="post-nav__label">下一篇 →</span>
      <span class="post-nav__title">{{ adjacent.next.title }}</span>
    </RouterLink>
  </nav>
</template>
