<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { driveApi, postsApi, siteApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { DriveFile, PostListItem, SiteOverview } from '@/api/types'
import PageShell from '@/components/PageShell.vue'
import Pagination from '@/components/Pagination.vue'
import DriveFileIcon from '@/components/DriveFileIcon.vue'
import PostCard from '@/components/PostCard.vue'
import CloudSky from '@/components/CloudSky.vue'
import HeroAvatar from '@/components/HeroAvatar.vue'
import PostActions from '@/components/PostActions.vue'
import SiteGlance from '@/components/SiteGlance.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical, setJsonLd, setMeta } from '@/utils/dom'
import { formatBytes, fromNow } from '@/utils/format'

const site = useSiteStore()
const auth = useAuthStore()
const toast = useToastStore()
const router = useRouter()

const posts = ref<PostListItem[]>([])
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const loading = ref(true)

const files = ref<DriveFile[]>([])
const fileTotal = ref(0)
const filesLoading = ref(true)
const overview = ref<SiteOverview | null>(null)

/**
 * 问候语跟着一天的时间走，比一句固定标语更像「有人在这里」。
 * 只在挂载时取一次，不随分钟变化——首页不会长开着盯这个字。
 */
const greeting = ref('你好')
function pickGreeting(): string {
  const hour = new Date().getHours()
  if (hour < 5) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 13) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
}

const eyebrow = computed(() => site.config.subtitle || site.title)
const heroText = computed(
  () => site.config.description || '这里记录关于代码、设计与生活的一些想法。',
)

async function loadPosts(target = 1): Promise<void> {
  loading.value = true
  try {
    const data = await postsApi.list({ page: target, size: site.config.posts_per_page || 8 })
    posts.value = data.items
    page.value = data.meta.page
    pages.value = data.meta.pages
    total.value = data.meta.total
  } catch (error) {
    toast.error(errorMessage(error, '文章加载失败'))
  } finally {
    loading.value = false
  }
}

/**
 * 公开资源 = 站长在网盘里打开了「对外开放」的文件。
 * 桌面是 4 列网格，取 8 个正好铺两行；再多就留给网盘页。
 */
async function loadFiles(): Promise<void> {
  filesLoading.value = true
  try {
    const data = await driveApi.publicList({ page: 1, size: 8 })
    files.value = data.items
    fileTotal.value = data.meta.total
  } catch {
    // 门禁关闭（私有模式）时路人会拿到 401，这只是「没有公开资源」，
    // 不该在首页弹一个红色报错打断阅读。
    files.value = []
    fileTotal.value = 0
  } finally {
    filesLoading.value = false
  }
}

/** 图片类文件直接用内联方式取回来当封面，其它类型走类型色块。 */
function previewUrl(file: DriveFile): string {
  return `${file.url}?inline=true&download=false`
}

/**
 * 站点汇总（信息条 + 标签云 + 时间线）。
 * 拿不到就当没有：私有站点下路人本来就会 401，首页不该因此变红。
 */
async function loadOverview(): Promise<void> {
  try {
    overview.value = await siteApi.overview()
  } catch {
    overview.value = null
  }
}

function changePage(target: number): void {
  void loadPosts(target).then(() => window.scrollTo({ top: 0 }))
}

/** 随机漫步：跳到抽中的那篇文章。 */
function onRandom(post: PostListItem): void {
  void router.push(`/posts/${post.slug}`)
}

/**
 * 喜欢数变化时同步卡片角标与首页统计条。
 *
 * 计数只在列表项上改一个字段，所以替换整项而不是原地改属性——
 * 原地改不会触发依赖 `post` 的渲染，得靠 Vue 的深度侦听，不如换引用明确。
 * 统计条的「次喜欢」是站点总数，跟着同一份增量走。
 */
function onLikeChange(post: PostListItem, likeCount: number): void {
  const index = posts.value.findIndex((item) => item.id === post.id)
  if (index === -1) return
  const delta = likeCount - posts.value[index].like_count
  if (delta === 0) return
  posts.value[index] = { ...posts.value[index], like_count: likeCount }
  if (overview.value) {
    overview.value = {
      ...overview.value,
      total_likes: Math.max(0, overview.value.total_likes + delta),
    }
  }
}

function applySeo(): void {
  applyDocumentTitle()
  setMeta('description', site.config.description)
  setMeta('keywords', site.config.keywords)
  // 首页此前只有 description，分享到聊天窗口/社交平台会退化成无标题无图的裸链接。
  setMeta('og:title', site.title, 'property')
  setMeta('og:type', 'website', 'property')
  setMeta('og:description', site.config.description, 'property')
  setMeta('og:url', window.location.origin + '/', 'property')
  const shareImage = site.config.default_og_image
  if (shareImage) setMeta('og:image', shareImage, 'property')
  setMeta('twitter:card', shareImage ? 'summary_large_image' : 'summary')
  setMeta('twitter:title', site.title)
  setMeta('twitter:description', site.config.description)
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
  greeting.value = pickGreeting()
  applySeo()
  await Promise.all([loadPosts(1), loadFiles(), loadOverview()])
})

watch(() => site.config.posts_per_page, () => void loadPosts(1))
</script>

<template>
  <PageShell bleed>
    <section class="hero cs-hero">
      <CloudSky variant="hero" />
      <div class="shell shell--content hero__inner">
        <div class="hero__copy">
          <p class="hero__eyebrow t-caption">
            <svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-cloud" /></svg>
            {{ eyebrow }}
          </p>
          <h1 class="hero__title">
            写代码，也写点<br /><span>有意思的东西。</span>
          </h1>
          <p class="hero__lead t-body">{{ heroText }}</p>
        </div>
        <HeroAvatar />
      </div>
    </section>

    <!--
      信息条 + 标签云/时间线紧贴在 hero 下方：读者落地第一眼除了标题，
      还应该知道这个站写了多少、写了多久、别人在读什么。
    -->
    <SiteGlance :overview="overview" />

    <section class="section section--posts">
      <div class="shell shell--content">
        <header class="section-head">
          <h2 class="t-title-2">最近文章</h2>
          <span class="t-caption c-tertiary">共 {{ total }} 篇</span>
        </header>
        <div class="card-grid">
          <template v-if="loading">
            <div v-for="index in 4" :key="`post-skeleton-${index}`" class="card card-skeleton">
              <div class="skeleton card-skeleton__thumb" />
              <div class="card-skeleton__body">
                <div class="skeleton" style="height: 18px; width: 62%" />
                <div class="skeleton" style="height: 13px; width: 92%" />
                <div class="skeleton" style="height: 13px; width: 46%" />
              </div>
            </div>
          </template>
          <template v-else>
            <PostCard
              v-for="post in posts"
              :key="post.id"
              :post="post"
              tile
              :show-summary="false"
              :author-name="site.config.author"
              :author-avatar="site.config.avatar"
              class="reveal"
            />
          </template>
        </div>

        <div v-if="!loading && !posts.length" class="empty-state">
          <p class="empty-state__title">还没有发布任何文章</p>
        </div>

        <Pagination
          v-if="pages > 1"
          :page="page"
          :pages="pages"
          :total="total"
          @update:page="changePage"
        />
        <PostActions :posts="posts" @random="onRandom" @like-change="onLikeChange" />
      </div>
    </section>

    <!--
      公开资源是首页第二块内容，即使一个都没开放也保留版位——首页的
      结构不该因为数据空了就少一节；空态只给站长一句「去网盘开放几个」，
      路人看到的是干净的「还没有公开的资源」。
    -->
    <section class="section section--resources">
      <div class="shell shell--content">
        <header class="section-head">
          <h2 class="t-title-2">公开资源</h2>
          <span class="t-caption c-tertiary">
            {{ files.length ? `共 ${fileTotal} 个文件，可直接下载` : '站长开放的文件会出现在这里' }}
          </span>
        </header>

        <div class="card-grid">
          <template v-if="filesLoading">
            <div v-for="index in 4" :key="`file-skeleton-${index}`" class="card card-skeleton">
              <div class="skeleton card-skeleton__thumb" />
              <div class="card-skeleton__body">
                <div class="skeleton" style="height: 18px; width: 62%" />
                <div class="skeleton" style="height: 13px; width: 92%" />
                <div class="skeleton" style="height: 13px; width: 46%" />
              </div>
            </div>
          </template>
          <template v-else>
            <div
              v-for="file in files"
              :key="file.id"
              class="card file-card reveal"
            >
              <span class="file-card__media">
                <img
                  v-if="file.is_image"
                  class="file-card__image"
                  :src="previewUrl(file)"
                  alt=""
                  loading="lazy"
                  decoding="async"
                />
                <DriveFileIcon v-else fill :ext="file.ext" :mime="file.mime_type" />
              </span>
              <span class="file-card__body">
                <span class="file-card__name">{{ file.filename }}</span>
                <span class="file-card__meta t-caption c-tertiary">
                  {{ formatBytes(file.size_bytes) }} · {{ fromNow(file.created_at) }}
                  <template v-if="file.download_count"> · {{ file.download_count }} 次下载</template>
                </span>
                <!--
                  下载只由这个按钮触发：卡片本身不再是链接，免得路人随手
                  点一下标题就把文件拉了下来。接口默认 Content-Disposition:
                  attachment，并自己累加下载次数。
                -->
                <a class="btn btn--xs file-card__download" :href="file.url" :download="file.filename">
                  下载
                </a>
              </span>
            </div>
          </template>
        </div>

        <div v-if="!filesLoading && !files.length" class="empty-state">
          <p class="empty-state__title">还没有公开的资源</p>
          <RouterLink v-if="auth.isAuthenticated" to="/admin/drive" class="btn btn--ghost">
            去网盘开放几个 →
          </RouterLink>
        </div>
      </div>
    </section>
  </PageShell>
</template>

<style scoped>
.hero {
  position: relative;
  /* 云景框景：天空由内联 SVG 绘制，跟随主题 */
  background: var(--cs-sky);
  min-height: 40vh;
  display: grid;
  place-items: center;
  padding: var(--s-7) var(--s-3) var(--s-6);
  overflow: hidden;
}
.hero :deep(.cs-sky-art) {
  z-index: 0;
}
.hero__inner {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1fr 190px;
  gap: 28px;
  align-items: center;
  text-align: left;
}
.hero__eyebrow {
  display: flex;
  align-items: center;
  gap: 8px;
  text-transform: uppercase;
  letter-spacing: 0.16em;
  color: var(--cs-blurple);
}
.hero__title {
  font-family: var(--font-display);
  font-size: clamp(36px, 5.4vw, 62px);
  line-height: 1.18;
  letter-spacing: -0.04em;
  font-weight: 800;
  margin: 16px 0 20px;
  text-wrap: balance;
}
.hero__title span {
  color: var(--cs-blurple);
}
.hero__lead {
  max-width: 33em;
  color: var(--cs-ink2);
  text-wrap: pretty;
}
@media (max-width: 760px) {
  .hero__inner {
    grid-template-columns: 1fr;
    text-align: center;
  }
  .hero__eyebrow {
    justify-content: center;
  }
}

/* ============ 卡片网格 ============ */

/* 首页的两块内容（最近文章 / 公开资源）用同一套「学习通式竖排卡片」：
   封面顶天立地，标题与信息行排在封面下方，卡片之间横向并排成网格。
   竖排比横条更像一个可扫读的画廊：一眼能比出封面与标题。 */
.card-grid {
  display: grid;
  /* 每列约 268px：1140px 版心正好排下 4 列，与学习通的四列课程卡一致；
     卡片多了会自动折行，窄屏退回两列 / 一列。 */
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: var(--s-3);
  align-items: stretch;
}

@media (max-width: 1023px) {
  .card-grid {
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  }
}

@media (max-width: 560px) {
  .card-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-2);
  margin-bottom: var(--s-3);
}

.section--resources {
  padding-top: 0;
}

/* 信息条已经替「最近文章」挡掉了 hero 与列表之间的空白，
   这里收一半内边距，免得两段留白叠在一起。 */
.section--posts {
  padding-top: var(--s-6);
}

/* ============ 资源卡 ============ */

/* 资源卡与文章卡同构：封面位在上，文件名与信息在下，
   下载按钮跟在信息后面——竖排才放得下按钮而不显拥挤。 */
.file-card {
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
  padding: 0;
  color: inherit;
  text-decoration: none;
  overflow: hidden;
}
/* 资源卡不做 hover 效果：它本身不是链接（只有「下载」按钮是），
   浮起来会让人以为整张卡能点。这里只把阴影压回常态，
   不写 transform —— 免得盖掉 .reveal 的入场动画。 */
.file-card:hover {
  box-shadow: var(--shadow-card);
  color: inherit;
}
.file-card__media {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: var(--c-bg-alt);
  overflow: hidden;
}
.file-card__image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.file-card__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px 14px;
}
.file-card__name {
  font-size: 15px;
  line-height: 1.35;
  font-weight: 700;
  /* 长文件名不撑破网格：两行截断 */
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.file-card__meta {
  margin-top: auto;
}
/* 下载按钮跟在信息下面，永远不换行。 */
.file-card__download {
  align-self: flex-start;
  margin-top: 2px;
}

/* ============ 骨架屏 ============ */

.card-skeleton {
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
  padding: 0;
  overflow: hidden;
}
.card-skeleton__thumb {
  flex: 0 0 auto;
  width: 100%;
  aspect-ratio: 16 / 9;
  border-radius: 0;
}
.card-skeleton__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px 14px;
}

@media (max-width: 734px) {
  .hero {
    min-height: 44vh;
    padding: 60px var(--s-3);
  }
  .hero__title {
    font-size: var(--fs-title-1);
  }
}
</style>
