<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import type { PostListItem } from '@/api/types'
import { formatDate, formatNumber } from '@/utils/format'
import { IconEye, IconHeart, IconPin } from './icons'
import PostMeta from './PostMeta.vue'
import TagPill from './TagPill.vue'

const props = withDefaults(
  defineProps<{
    post: PostListItem
    compact?: boolean
    /** 竖排卡片：封面只在有真实封面图时才出现，没有封面就用纯文字排版。 */
    tile?: boolean
    /** 卡片上是否显示摘要。 */
    showSummary?: boolean
    /** 信息行左侧的作者署名（来自站点配置）。 */
    authorName?: string
    authorAvatar?: string
  }>(),
  {
    compact: false,
    tile: false,
    showSummary: true,
    authorName: '',
    authorAvatar: '',
  },
)

/** 封面右下角的时长角标。 */
const readingBadge = computed(() =>
  props.post.reading_min > 0 ? `${props.post.reading_min} 分钟` : '不到 1 分钟',
)
</script>

<template>
  <article class="post-card" :class="{ 'post-card--tile': tile }">
    <!--
      No explicit aria-label: the link wraps the cover, the title and the
      summary, so the accessible name is derived from that text. Overriding it
      with just the title hid the visible summary from assistive tech and
      tripped axe's label-content-name-mismatch rule.
    -->
    <RouterLink class="post-card__link" :to="`/posts/${post.slug}`">
      <!--
        封面只在有真图时渲染：以前缺图会拿一块大渐变占位图兜底，面积一大
        反而像素材没加载出来。没有封面就用纯排版，卡片高度由文字撑住。
      -->
      <span v-if="tile && post.cover_url" class="post-card__cover-wrap">
        <img
          class="post-card__cover"
          :src="post.cover_url"
          alt=""
          width="640"
          height="360"
          loading="lazy"
          decoding="async"
        />
        <span v-if="post.view_count || post.like_count > 0" class="post-card__badges">
          <span v-if="post.view_count" class="post-card__badge">
            <IconEye :size="12" :stroke="1.7" />{{ formatNumber(post.view_count) }}
          </span>
          <span v-if="post.like_count > 0" class="post-card__badge">
            <IconHeart :size="12" :stroke="1.7" />{{ formatNumber(post.like_count) }}
          </span>
        </span>
        <span class="post-card__badge post-card__badge--right">{{ readingBadge }}</span>
      </span>
      <img
        v-else-if="post.cover_url && !compact"
        class="post-card__cover"
        :src="post.cover_url"
        alt=""
        width="640"
        height="360"
        loading="lazy"
        decoding="async"
      />
      <h2 class="post-card__title">
        <span v-if="post.is_pinned" class="post-card__pin" title="置顶">
          <IconPin :size="14" /><span class="sr-only">置顶</span>
        </span>{{ post.title }}
      </h2>
      <p v-if="showSummary && post.summary" class="post-card__summary">{{ post.summary }}</p>
    </RouterLink>
    <!--
      标签单独占一行：窄卡片里和署名、日期挤在同一行时，标签会被压成竖排
      单字，还会在卡片右缘被裁掉一半。
    -->
    <span v-if="tile && post.tags.length" class="post-card__tags">
      <TagPill v-for="tag in post.tags.slice(0, 2)" :key="tag.id" :tag="tag" />
    </span>
    <div class="post-card__foot">
      <template v-if="tile">
        <span v-if="authorName" class="post-card__author">
          <img
            v-if="authorAvatar"
            class="post-card__avatar"
            :src="authorAvatar"
            :alt="authorName"
            loading="lazy"
            decoding="async"
          />
          <span class="post-card__author-name">{{ authorName }}</span>
        </span>
        <time v-if="post.published_at" class="post-card__date" :datetime="post.published_at">
          {{ formatDate(post.published_at) }}
        </time>
      </template>
      <template v-else>
        <PostMeta
          :published-at="post.published_at"
          :reading-min="post.reading_min"
          :view-count="post.view_count"
          :comment-count="post.comment_count"
          show-views
        />
        <span class="row wrap" style="gap: 6px">
          <TagPill v-for="tag in post.tags.slice(0, 3)" :key="tag.id" :tag="tag" />
        </span>
      </template>
    </div>
  </article>
</template>

<style scoped>
/* 卡片标题是链接里的文字：a 的默认色是链接蓝，跟参考图的深色标题不符，
   这里让链接继承卡片的正文色，标题就跟着 --c-ink 走。 */
.post-card__link {
  display: block;
  color: inherit;
}

.post-card__link:hover {
  color: inherit;
}

.post-card__pin {
  display: inline-flex;
  align-items: center;
  margin-right: 4px;
  vertical-align: -2px;
  color: var(--c-accent);
}

/* ============ 竖排卡片 ============ */

.post-card--tile {
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}

.post-card--tile .post-card__cover-wrap {
  position: relative;
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: var(--c-bg-alt);
  overflow: hidden;
}

/* 封面在竖排卡片里贴边：圆角交给卡片自己裁，不留内边距 */
.post-card--tile .post-card__cover {
  margin-bottom: 0;
  border-radius: 0;
  aspect-ratio: 16 / 9;
}

.post-card--tile .post-card__title {
  margin: 16px 16px 0;
  font-size: 16px;
  line-height: 1.45;
  /* 两行截断：卡片高度才是稳定的 */
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.post-card--tile .post-card__summary {
  margin: 8px 16px 0;
  font-size: 14px;
  line-height: 1.55;
  -webkit-line-clamp: 2;
}

/* 信息行贴卡片底部：头像 + 署名 + 日期 */
.post-card--tile .post-card__foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: auto;
  padding: 16px;
  min-width: 0;
}

.post-card__author {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 0 1 auto;
}

.post-card__avatar {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  object-fit: cover;
  flex: 0 0 auto;
}

.post-card__author-name {
  font-size: 13px;
  color: var(--c-ink-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.post-card__date {
  font-size: 13px;
  color: var(--c-ink-muted);
  white-space: nowrap;
  flex: 0 0 auto;
  margin-left: auto;
}

.post-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 12px 16px 0;
}

/* 封面下缘的角标：观看数 / 喜欢数 / 时长。 */
.post-card__badges {
  position: absolute;
  left: 8px;
  bottom: 8px;
  display: inline-flex;
  gap: 8px;
}

.post-card__badge {
  position: absolute;
  left: 8px;
  bottom: 8px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-size: 12px;
  line-height: 1.6;
  white-space: nowrap;
}

/* 组内的角标回到文档流，由 .post-card__badges 统一摆位。 */
.post-card__badges .post-card__badge {
  position: static;
}

.post-card__badge--right {
  left: auto;
  right: 8px;
}

/* 非竖排卡片（标签页等）沿用原来的信息行排法 */
.post-card:not(.post-card--tile) .post-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  margin-top: var(--s-2);
  gap: var(--s-2);
}
</style>
