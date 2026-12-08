<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { commentsApi, postsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { AdjacentPosts, Comment, PostDetail, PostListItem } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import CommentTree from '@/components/CommentTree.vue'
import CoverPlaceholder from '@/components/CoverPlaceholder.vue'
import EmptyState from '@/components/EmptyState.vue'
import LikeButton from '@/components/LikeButton.vue'
import MarkdownBody from '@/components/MarkdownBody.vue'
import PageShell from '@/components/PageShell.vue'
import PostMeta from '@/components/PostMeta.vue'
import PostNav from '@/components/PostNav.vue'
import RelatedPosts from '@/components/RelatedPosts.vue'
import ShareBar from '@/components/ShareBar.vue'
import TagPill from '@/components/TagPill.vue'
import TocSidebar from '@/components/TocSidebar.vue'
import { useSiteStore } from '@/stores/site'
import { absoluteUrl, applyDocumentTitle, setCanonical, setJsonLd, setMeta } from '@/utils/dom'
import { stripHtml } from '@/utils/format'

const route = useRoute()
const site = useSiteStore()

const post = ref<PostDetail | null>(null)
const adjacent = ref<AdjacentPosts | null>(null)
const related = ref<PostListItem[]>([])
const comments = ref<Comment[]>([])
const loading = ref(true)
const error = ref('')

const slug = computed(() => String(route.params.slug ?? ''))
const commentsEnabled = computed(() => site.config.comments_enabled)
const canonical = computed(() => window.location.origin + `/posts/${slug.value}`)

async function load(slugValue: string): Promise<void> {
  loading.value = true
  error.value = ''
  post.value = null
  comments.value = []
  related.value = []
  try {
    post.value = await postsApi.detail(slugValue)
    document.title = ''
    applySeo()
    const [nav, rel] = await Promise.all([
      postsApi.adjacent(slugValue).catch(() => null),
      postsApi.related(slugValue).catch(() => []),
    ])
    adjacent.value = nav
    related.value = rel.slice(0, 3)
    if (commentsEnabled.value) {
      comments.value = await commentsApi.forPost(post.value.id).catch(() => [])
    }
  } catch (loadError) {
    error.value = errorMessage(loadError, '文章不存在或已被删除')
  } finally {
    loading.value = false
  }
}

function applySeo(): void {
  const item = post.value
  if (!item) return
  applyDocumentTitle(item.title)
  setMeta('description', item.summary || stripHtml(item.content_html))
  setMeta('keywords', item.tags.map((tag) => tag.name).join(','))
  setMeta('og:title', item.title, 'property')
  setMeta('og:type', 'article', 'property')
  setMeta('og:description', item.summary || stripHtml(item.content_html), 'property')
  // 封面缺省时退回站点的默认分享图——后台「默认分享图」设置本来就在，
  // 只是从没被读过，于是没封面的文章分享出去是一张空白卡片。
  const shareImage = absoluteUrl(item.cover_url || site.config.default_og_image)
  if (shareImage) setMeta('og:image', shareImage, 'property')
  setMeta('article:published_time', item.published_at ?? '', 'property')
  setMeta('twitter:card', shareImage ? 'summary_large_image' : 'summary')
  setMeta('twitter:title', item.title)
  setMeta('twitter:description', item.summary || stripHtml(item.content_html))
  setMeta('twitter:image', shareImage)
  setCanonical(canonical.value)
  setJsonLd('ld-article', {
    '@context': 'https://schema.org',
    '@type': 'BlogPosting',
    headline: item.title,
    description: item.summary || stripHtml(item.content_html),
    datePublished: item.published_at,
    dateModified: item.updated_at,
    author: { '@type': 'Person', name: site.config.author || site.title },
    mainEntityOfPage: canonical.value,
    image: shareImage ? [shareImage] : undefined,
  })
}

async function reloadComments(): Promise<void> {
  if (!post.value) return
  comments.value = await commentsApi.forPost(post.value.id).catch(() => [])
}

onMounted(() => void load(slug.value))
watch(slug, (value) => {
  if (value) void load(value)
})
</script>

<template>
  <PageShell width="content">
    <div v-if="loading" class="stack stack-3 post-loading">
      <AppSkeleton :rows="2" />
      <AppSkeleton :rows="6" />
    </div>

    <EmptyState
      v-else-if="error || !post"
      title="找不到这篇文章"
      :description="error || '它可能已被删除，或链接有误。'"
      action-label="回到首页"
      action-to="/"
    />

    <article v-else class="post-view">
      <header class="post-head">
        <div class="row wrap" style="gap: 6px">
          <TagPill v-for="tag in post.tags" :key="tag.id" :tag="tag" />
        </div>
        <h1 class="t-title-1 post-title">{{ post.title }}</h1>
        <PostMeta
          :published-at="post.published_at"
          :reading-min="post.reading_min"
          :view-count="post.view_count"
          :comment-count="post.comment_count"
          show-views
        />
        <img
          v-if="post.cover_url"
          class="media post-cover"
          :src="post.cover_url"
          :alt="post.title"
          fetchpriority="high"
          decoding="async"
        />
        <CoverPlaceholder
          v-else
          class="post-cover-ph"
          :seed="post.slug"
          :glyph="post.title"
          radius="lg"
        />
      </header>

      <div class="post-layout">
        <TocSidebar :items="post.toc" />
        <div class="post-main">
          <MarkdownBody :html="post.content_html" />
          <LikeButton :slug="post.slug" :like-count="post.like_count" />
          <ShareBar :url="canonical" :title="post.title" />
        </div>
      </div>

      <PostNav :adjacent="adjacent" />

      <section v-if="commentsEnabled" id="comments" class="comment-section">
        <CommentTree :comments="comments" :post-id="post.id" :allow-anonymous="false" @submitted="reloadComments" />
      </section>

      <RelatedPosts :posts="related" />
    </article>
  </PageShell>
</template>

<style scoped>
.post-loading {
  padding-top: var(--s-5);
  /* 骨架屏期间把页脚顶到视口之外：正文加载完会把页面撑高，
     若此时页脚还在首屏，它被推下去会被计成 CLS。 */
  min-height: 120vh;
}
.post-view {
  display: flex;
  flex-direction: column;
  gap: var(--s-6);
  padding-top: var(--s-4);
}
.post-head {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--s-2);
  text-align: center;
}
.post-title {
  margin-top: var(--s-1);
  text-wrap: balance;
}
.post-cover {
  margin-top: var(--s-3);
  width: 100%;
  /* 显式比例：图片加载前后都占位，避免 CLS（Lighthouse 会报 "Media element lacking an explicit size"）。 */
  aspect-ratio: 16 / 9;
  max-height: 460px;
  object-fit: cover;
}
/* 无封面时的渐变占位符：与真实封面同宽同位，标题不会被孤立在一大片留白里 */
.post-cover-ph {
  margin-top: var(--s-3);
}
.post-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--s-4);
}
/* 两列布局下把正文固定在第二列：无目录时 TocSidebar 不渲染，
   若不显式指定，.post-main 会被网格自动塞进第一列那条 208px 窄栏，
   正文向左挤成窄条。窄屏是单列布局（components.css 已在 ≤1100px 切换），
   此时不设 grid-column，避免产生多余的隐式列。 */
@media (min-width: 1101px) {
  .post-main {
    grid-column: 2;
  }
}
.comment-section {
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
  padding-top: var(--s-4);
  border-top: 1px solid var(--c-hairline);
}
@media (max-width: 900px) {
  .post-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
