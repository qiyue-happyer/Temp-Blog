<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { PostListItem } from '@/api/types'
import CoverPlaceholder from './CoverPlaceholder.vue'
import PostMeta from './PostMeta.vue'
import TagPill from './TagPill.vue'

withDefaults(defineProps<{ post: PostListItem; compact?: boolean }>(), { compact: false })
</script>

<template>
  <article class="post-card">
    <!--
      No explicit aria-label: the link wraps the cover, the title and the
      summary, so the accessible name is derived from that text. Overriding it
      with just the title hid the visible summary from assistive tech and
      tripped axe's label-content-name-mismatch rule.
    -->
    <RouterLink :to="`/posts/${post.slug}`">
      <img
        v-if="post.cover_url && !compact"
        class="post-card__cover"
        :src="post.cover_url"
        alt=""
        loading="lazy"
        decoding="async"
      />
      <CoverPlaceholder
        v-else-if="!compact"
        class="post-card__cover-ph"
        :seed="post.slug"
        :glyph="post.title"
        radius="sm"
      />
      <h2 class="post-card__title">
        <span v-if="post.is_pinned" aria-label="置顶" title="置顶">📌 </span>{{ post.title }}
      </h2>
      <p v-if="post.summary" class="post-card__summary">{{ post.summary }}</p>
    </RouterLink>
    <div class="row row--between wrap" style="margin-top: var(--s-2); gap: var(--s-2)">
      <PostMeta
        :published-at="post.published_at"
        :reading-min="post.reading_min"
        :view-count="post.view_count"
        :comment-count="post.comment_count"
        show-views
      />
      <div class="row wrap" style="gap: 6px">
        <TagPill v-for="tag in post.tags.slice(0, 3)" :key="tag.id" :tag="tag" />
      </div>
    </div>
  </article>
</template>
