<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { postsApi, tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { PostListItem, Tag } from '@/api/types'
import PageShell from '@/components/PageShell.vue'
import Pagination from '@/components/Pagination.vue'
import AppSkeleton from '@/components/AppSkeleton.vue'
import PostCardRow from '@/components/PostCardRow.vue'
import PostList from '@/components/PostList.vue'
import TagPill from '@/components/TagPill.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical, setJsonLd, setMeta } from '@/utils/dom'

const site = useSiteStore()
const auth = useAuthStore()
const toast = useToastStore()

const posts = ref<PostListItem[]>([])
const featured = ref<PostListItem[]>([])
const tags = ref<Tag[]>([])
const loading = ref(true)
const page = ref(1)
const pages = ref(1)
const total = ref(0)

const heroTitle = computed(() => site.config.subtitle || site.title)
const heroText = computed(
  () => site.config.description || '这里记录关于代码、设计与生活的一些想法。',
)

async function loadTags(): Promise<void> {
  try {
    const all = await tagsApi.list()
    tags.value = [...all].sort((a, b) => (b.post_count ?? 0) - (a.post_count ?? 0)).slice(0, 12)
  } catch {
    tags.value = []
  }
}

async function loadPosts(target = 1): Promise<void> {
  loading.value = true
  try {
    const data = await postsApi.list({ page: target, size: site.config.posts_per_page || 8 })
    posts.value = data.items
    page.value = data.meta.page
    pages.value = data.meta.pages
    total.value = data.meta.total
    if (target === 1) {
      featured.value = data.items.filter((item) => item.is_pinned).slice(0, 2)
    }
  } catch (error) {
    toast.error(errorMessage(error, '文章加载失败'))
  } finally {
    loading.value = false
  }
}

function changePage(target: number): void {
  void loadPosts(target).then(() => window.scrollTo({ top: 0 }))
}

function applySeo(): void {
  applyDocumentTitle()
  setMeta('description', site.config.description)
  setMeta('keywords', site.config.keywords)
  setCanonical(window.location.origin + '/')
  setJsonLd('ld-website', {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    name: site.title,
    url: window.location.origin + '/',
    description: site.config.description,
  })
}

onMounted(async () => {
  applySeo()
  await Promise.all([loadPosts(1), loadTags()])
})

watch(() => site.config.posts_per_page, () => void loadPosts(1))
</script>

<template>
  <PageShell bleed>
    <section class="hero">
      <div class="hero__inner">
        <p class="hero__eyebrow t-caption">{{ site.config.author ? `by ${site.config.author}` : 'PERSONAL BLOG' }}</p>
        <h1 class="t-display-1 hero__title">{{ heroTitle }}</h1>
        <p class="hero__lead t-body c-secondary">{{ heroText }}</p>
        <div class="hero__actions">
          <RouterLink to="/tags" class="btn">开始阅读</RouterLink>
          <RouterLink to="/about" class="btn btn--ghost">关于这里</RouterLink>
        </div>
      </div>
    </section>

    <section v-if="featured.length || loading" class="section section--featured">
      <div class="shell shell--narrow">
        <header class="section-head">
          <h2 class="t-title-2">精选</h2>
          <!-- 归档只有站长能进，路人看不到入口 -->
          <RouterLink v-if="auth.isAuthenticated" to="/archive" class="section-head__more t-caption">查看全部 →</RouterLink>
        </header>
        <!--
          Featured posts use the same horizontal row card as the latest list so
          the pinned entry reads as a wide banner instead of a tall centred
          card — the old grid left a lot of empty tinted space around it.
        -->
        <div class="stack stack-2">
          <template v-if="loading">
            <div v-for="index in 2" :key="`featured-skeleton-${index}`" class="post-card post-card--row">
              <AppSkeleton :rows="3" />
            </div>
          </template>
          <PostCardRow v-for="post in featured" v-else :key="post.id" :post="post" class="reveal" />
        </div>
      </div>
    </section>

    <section class="section section--tight">
      <div class="shell shell--narrow">
        <header class="section-head">
          <h2 class="t-title-2">最新文章</h2>
          <span class="t-caption c-tertiary">共 {{ total }} 篇</span>
        </header>

        <PostList
          layout="row"
          :posts="posts"
          :loading="loading"
          empty-title="还没有发布任何文章"
          empty-description="登录后台写下第一篇吧。"
        />

        <Pagination
          v-if="pages > 1"
          :page="page"
          :pages="pages"
          :total="total"
          @update:page="changePage"
        />

        <div v-if="tags.length" class="tag-cloud">
          <span class="t-caption c-tertiary">标签</span>
          <TagPill
            v-for="tag in tags"
            :key="tag.id"
            :tag="tag"
            :count="tag.post_count"
          />
        </div>
      </div>
    </section>
  </PageShell>
</template>

<style scoped>
.hero {
  position: relative;
  min-height: 70vh;
  display: grid;
  place-items: center;
  text-align: center;
  padding: var(--s-8) var(--s-3);
  overflow: hidden;
}
.hero::before {
  content: '';
  position: absolute;
  inset: -20%;
  background: var(--gradient-hero);
  filter: blur(60px);
  pointer-events: none;
  /**
   * The wash is clipped by the hero box, so at the top edge it used to start at
   * full strength and read as a tinted band under the nav. Ramping the opacity
   * in from the edge turns that cut into a fade.
   */
  mask-image: var(--mask-hero-fade);
}
.hero__inner {
  position: relative;
  max-width: 760px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--s-2);
}
.hero__eyebrow {
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: var(--c-ink-muted);
}
.hero__title {
  max-width: 15ch;
  text-wrap: balance;
}
.hero__lead {
  max-width: 34em;
  margin-top: var(--s-1);
}
.hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: var(--s-3);
  justify-content: center;
}
.section--featured {
  background: var(--c-bg-alt);
  /* Featured posts are a banner strip now, not a gallery: trim the vertical
     rhythm so the tinted band hugs its content. */
  padding: var(--s-6) 0;
}
.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-2);
  margin-bottom: var(--s-3);
}
.section-head__more {
  color: var(--c-link);
}
.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: var(--s-5);
  padding-top: var(--s-4);
  border-top: 1px solid var(--c-hairline);
}
@media (max-width: 734px) {
  .section--featured {
    padding: var(--s-5) 0;
  }
  .hero {
    min-height: 60vh;
    padding: 60px var(--s-3);
  }
}
</style>
