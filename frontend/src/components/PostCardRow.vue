<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { PostListItem } from '@/api/types'
import CoverPlaceholder from './CoverPlaceholder.vue'
import PostMeta from './PostMeta.vue'
import TagPill from './TagPill.vue'

/**
 * Horizontal compact card used by list layouts (home "latest", tag pages when a
 * dense listing is wanted). Cover sits on the left as a fixed-ratio thumbnail;
 * title, summary and meta flow on the right.
 *
 * `dense` shrinks every dimension (thumb, padding, fonts) for grids where the
 * card should read as a wide, short strip rather than a panel.
 *
 * `showSummary=false` drops the summary line entirely — the home page wants the
 * card to stay one line tall, and the full text belongs to the detail page.
 */
withDefaults(
  defineProps<{ post: PostListItem; dense?: boolean; showSummary?: boolean }>(),
  { dense: false, showSummary: true },
)
</script>

<template>
  <article class="post-card post-card--row" :class="{ 'post-card--dense': dense }">
    <RouterLink class="post-card__row-link" :to="`/posts/${post.slug}`">
      <!--
        Same a11y reasoning as PostCard: no aria-label on the link, the visible
        text is the accessible name (axe label-content-name-mismatch).
      -->
      <span v-if="post.cover_url" class="post-card__row-thumb">
        <img
          class="post-card__row-img"
          :src="post.cover_url"
          alt=""
          loading="lazy"
          decoding="async"
        />
      </span>
      <CoverPlaceholder
        v-else
        class="post-card__row-thumb"
        :seed="post.slug"
        :glyph="post.title"
        radius="sm"
        :ratio="dense ? '16 / 9' : '1 / 1'"
      />
      <span class="post-card__row-body">
        <span class="post-card__row-head">
          <span v-if="post.is_pinned" class="post-card__row-pin" title="置顶">📌</span>
          <h2 class="post-card__row-title">{{ post.title }}</h2>
        </span>
        <span v-if="showSummary && post.summary" class="post-card__row-summary">{{ post.summary }}</span>
        <!--
          时间、阅读量与标签收在同一个脚注区：普通排版时上下两行，密集排版
          时并排成一行——横向卡片的高度预算很紧，少一行就矮一截。
        -->
        <span class="post-card__row-foot">
          <PostMeta
            class="post-card__row-meta"
            :published-at="post.published_at"
            :reading-min="post.reading_min"
            :view-count="post.view_count"
            :comment-count="post.comment_count"
            show-views
          />
          <span v-if="post.tags.length" class="post-card__row-tags">
            <TagPill v-for="tag in post.tags.slice(0, 3)" :key="tag.id" :tag="tag" />
          </span>
        </span>
      </span>
    </RouterLink>
  </article>
</template>

<style scoped>
.post-card--row {
  padding: var(--s-3);
}

.post-card__row-link {
  display: flex;
  gap: var(--s-3);
  align-items: stretch;
  color: inherit;
}

.post-card__row-thumb {
  flex: 0 0 auto;
  width: 168px;
  align-self: flex-start;
  border-radius: var(--r-sm);
  overflow: hidden;
}

.post-card__row-img {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: var(--r-sm);
  background: var(--c-bg-alt);
}

.post-card__row-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* 脚注区：普通排版下 meta 与标签各占一行，密集排版下并成一行。 */
.post-card__row-foot {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: auto;
}

.post-card__row-head {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.post-card__row-pin {
  flex: 0 0 auto;
}

.post-card__row-title {
  font-family: var(--font-display);
  font-size: 18px;
  line-height: 1.3;
  letter-spacing: -0.006em;
  font-weight: 700;
  color: var(--c-ink);
}

.post-card__row-summary {
  color: var(--c-ink-secondary);
  font-size: 14px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.post-card__row-meta {
  margin-top: auto;
}

.post-card__row-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

@media (max-width: 480px) {
  /* Stay horizontal on phones: shrink the thumb instead of stacking, the row
     shape is the whole point of this layout. */
  .post-card__row-thumb {
    width: 104px;
  }
  .post-card__row-title {
    font-size: 16px;
  }
  .post-card__row-summary {
    display: none;
  }
}

/* ============ 密集排版（首页的两块列表） ============ */

/* 首页的卡片要「宽而扁」：缩略图更小、内边距更紧、字号更轻，
   标题只留一行，高度压到 70px 上下。 */
.post-card--dense {
  padding: var(--s-2);
}

.post-card--dense .post-card__row-link {
  gap: var(--s-2);
  align-items: center;
}

.post-card--dense .post-card__row-thumb {
  width: 108px;
  align-self: center;
}

.post-card--dense .post-card__row-body {
  gap: 3px;
}

.post-card--dense .post-card__row-title {
  font-size: 15px;
  line-height: 1.25;
  /* 单行标题：卡片高度不能被标题折行撑开 */
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.post-card--dense .post-card__row-summary {
  font-size: 13px;
  line-height: 1.4;
  -webkit-line-clamp: 1;
}

.post-card--dense .post-card__row-meta {
  margin-top: 0;
}

/* 密集排版下脚注并成一行：时间/阅读量在左，标签在右，中间留空。 */
.post-card--dense .post-card__row-foot {
  flex-direction: row;
  align-items: center;
  gap: var(--s-2);
}

.post-card--dense .post-card__row-tags {
  gap: 4px;
  flex-wrap: nowrap;
  overflow: hidden;
}

@media (max-width: 480px) {
  .post-card--dense .post-card__row-thumb {
    width: 88px;
  }
  .post-card--dense .post-card__row-title {
    font-size: 14px;
  }
}
</style>
