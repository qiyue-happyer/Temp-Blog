<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import type { PostListItem } from '@/api/types'
import { formatDate, formatNumber } from '@/utils/format'
import CoverPlaceholder from './CoverPlaceholder.vue'
import PostMeta from './PostMeta.vue'
import TagPill from './TagPill.vue'

const props = withDefaults(
  defineProps<{
    post: PostListItem
    compact?: boolean
    /**
     * 学习通式竖排卡片：封面顶天立地，标题与信息行排在封面下方。
     * 首页的「最近文章」用它，卡片之间横向并排成网格。
     */
    tile?: boolean
    /** 卡片上是否显示摘要；首页不显示——简介留到详情页再展开。 */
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
        学习通式封面：整块版面贴在卡片顶部，观看数与时长像角标一样压在
        封面下缘。封面位由 CoverPlaceholder 兜底，卡片高度不会塌。
      -->
      <span v-if="tile" class="post-card__cover-wrap">
        <img
          v-if="post.cover_url"
          class="post-card__cover"
          :src="post.cover_url"
          alt=""
          loading="lazy"
          decoding="async"
        />
        <CoverPlaceholder
          v-else
          class="post-card__cover-ph"
          :seed="post.slug"
          :glyph="post.title"
          radius="sm"
        />
        <!-- 左角标是一组：阅读数与喜欢数并排，宽度随数字自然伸缩。 -->
        <span v-if="post.view_count || post.like_count > 0" class="post-card__badges">
          <span v-if="post.view_count" class="post-card__badge">
            <span aria-hidden="true">👁</span>{{ formatNumber(post.view_count) }}
          </span>
          <span v-if="post.like_count > 0" class="post-card__badge">
            <span aria-hidden="true">♥</span>{{ formatNumber(post.like_count) }}
          </span>
        </span>
        <span class="post-card__badge post-card__badge--right">{{ readingBadge }}</span>
      </span>
      <img
        v-else-if="post.cover_url && !compact"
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
      <p v-if="showSummary && post.summary" class="post-card__summary">{{ post.summary }}</p>
    </RouterLink>
    <div class="post-card__foot">
      <!-- 学习通的信息行：头像 + 署名 + 日期 -->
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
        <span v-if="post.tags.length" class="post-card__tags">
          <TagPill v-for="tag in post.tags.slice(0, 2)" :key="tag.id" :tag="tag" />
        </span>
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

/* ============ 学习通式竖排卡片 ============ */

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
.post-card--tile .post-card__cover,
.post-card--tile .post-card__cover-ph {
  margin-bottom: 0;
  border-radius: 0;
  aspect-ratio: 16 / 9;
}

/* 水印字按封面宽度缩放（占位符内部用 cqw，需要一个容器上下文） */
.post-card--tile .post-card__cover-ph {
  container-type: inline-size;
}

.post-card--tile .post-card__title {
  margin: 12px 14px 0;
  font-size: 17px;
  line-height: 1.4;
  /* 两行截断：卡片高度才是稳定的 */
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.post-card--tile .post-card__summary {
  margin: 6px 14px 0;
  font-size: 13px;
  line-height: 1.5;
  -webkit-line-clamp: 2;
}

/* 信息行贴卡片底部：头像 + 署名 + 日期 */
.post-card--tile .post-card__foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: auto;
  padding: 12px 14px 14px;
  min-width: 0;
}

.post-card__author {
  display: inline-flex;
  align-items: center;
  gap: 6px;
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
}

.post-card__tags {
  display: flex;
  gap: 4px;
  margin-left: auto;
  overflow: hidden;
}

/* 封面下缘的角标：观看数 / 喜欢数 / 时长。
   左侧是阅读与喜欢的一组（.post-card__badges 负责定位与间距），
   右侧是时长，单独绝对定位。 */
.post-card__badges {
  position: absolute;
  left: 8px;
  bottom: 8px;
  display: inline-flex;
  gap: 6px;
}

.post-card__badge {
  position: absolute;
  left: 8px;
  bottom: 8px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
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
