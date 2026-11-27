<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { PostListItem } from '@/api/types'

defineProps<{ posts: PostListItem[] }>()
</script>

<template>
  <section v-if="posts.length" class="stack stack-3">
    <h2 class="t-headline">相关阅读</h2>
    <div class="stack stack-2">
      <RouterLink
        v-for="post in posts"
        :key="post.id"
        :to="`/posts/${post.slug}`"
        class="post-card"
        style="padding: var(--s-3)"
      >
        <h3 class="post-card__title" style="font-size: 18px">{{ post.title }}</h3>
        <p v-if="post.summary" class="post-card__summary" style="-webkit-line-clamp: 2">
          {{ post.summary }}
        </p>
      </RouterLink>
    </div>
  </section>
</template>
