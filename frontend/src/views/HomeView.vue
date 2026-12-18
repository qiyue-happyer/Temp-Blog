<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { driveApi, postsApi, siteApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { DriveFile, PostListItem, SiteOverview } from '@/api/types'
import DriveFileIcon from '@/components/DriveFileIcon.vue'
import PageShell from '@/components/PageShell.vue'
import Pagination from '@/components/Pagination.vue'
import PostActions from '@/components/PostActions.vue'
import { IconArrowRight, IconClock, IconEye, IconHeart, IconPin } from '@/components/icons'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, setCanonical, setJsonLd, setMeta } from '@/utils/dom'
import { formatBytes, formatDate, formatNumber, fromNow } from '@/utils/format'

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

/** 首屏文案都来自后台「设置 → 首页文案」；留空时回退到这里，页面不会开天窗。 */
const DEFAULT_HERO_TITLE = '写代码，也写点\n有意思的东西。'
const DEFAULT_HERO_LEAD = '这里记录关于代码、设计与生活的一些想法。'

const heroKicker = computed(
  () => site.config.hero_kicker?.trim() || `${greeting.value} · ${eyebrow.value}`,
)
const heroTitleLines = computed(() => {
  const raw = (site.config.hero_title ?? '').replace(/\r/g, '').trim()
  const lines = (raw || DEFAULT_HERO_TITLE)
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
  return (lines.length ? lines : DEFAULT_HERO_TITLE.split('\n')).slice(0, 3)
})
const heroText = computed(
  () => site.config.hero_lead?.trim() || site.config.description || DEFAULT_HERO_LEAD,
)
const heroPrimaryLabel = computed(() => site.config.hero_cta_primary?.trim() || '开始阅读')
const heroSecondaryLabel = computed(() => site.config.hero_cta_secondary?.trim() || '关于我')

/** 列表行里的一小段元信息：阅读时长不足 1 分钟时给一句人话。 */
function readingLabel(minutes: number): string {
  return minutes > 0 ? `${minutes} 分钟` : '不到 1 分钟'
}

const topTags = computed(() => (overview.value?.tags ?? []).slice(0, 12))
const recentMonths = computed(() => {
  const months = overview.value?.months ?? []
  return months.length >= 2 ? months.slice(0, 6) : []
})
const filesPreview = computed(() => files.value.slice(0, 6))

/**
 * 三块小卡只在有内容时才出现，绝不留一张写着「还没有……」的空卡片。
 * 登录的站长即便文件还是空的，也保留一张带后台入口的小卡。
 */
const showFilesTile = computed(
  () => filesPreview.value.length > 0 || (auth.isAuthenticated && !filesLoading.value),
)
const hasBento = computed(
  () => topTags.value.length > 0 || recentMonths.value.length > 0 || showFilesTile.value,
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

/** 公开资源 = 站长在网盘里打开了「对外开放」的文件。 */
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

function scrollToPosts(): void {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const target = document.getElementById('recent-posts') ?? document.querySelector('.au-bento')
  target?.scrollIntoView({
    behavior: reduced ? 'auto' : 'smooth',
    block: 'start',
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
    <section class="au-hero">
      <div class="shell shell--content">
        <p class="au-kicker">{{ heroKicker }}</p>
        <h1 class="au-hero__title">
          <template v-for="(line, index) in heroTitleLines" :key="index">{{ line }}<br v-if="index < heroTitleLines.length - 1" /></template>
        </h1>
        <p class="au-hero__lead">{{ heroText }}</p>
        <div class="au-hero__actions">
          <button class="au-btn au-btn--primary" type="button" @click="scrollToPosts">
            {{ heroPrimaryLabel }}
            <IconArrowRight :size="16" :stroke="1.8" />
          </button>
          <RouterLink to="/about" class="au-btn au-btn--ghost">{{ heroSecondaryLabel }}</RouterLink>
        </div>
      </div>
    </section>

    <section id="recent-posts" class="au-section">
      <div class="shell shell--content">
        <header class="au-sec-head">
          <h2>最近文章</h2>
          <span v-if="!loading && total">{{ total }} 篇</span>
        </header>

        <div v-if="loading" class="au-feed au-feed--skeleton" aria-hidden="true">
          <div v-for="index in 4" :key="`feed-skeleton-${index}`" class="au-skel">
            <div class="skeleton au-skel__title" />
            <div class="skeleton au-skel__line" />
            <div class="skeleton au-skel__meta" />
          </div>
        </div>

        <ol v-else-if="posts.length" class="au-feed">
          <li v-for="(post, index) in posts" :key="post.id" class="reveal">
            <RouterLink
              class="au-item"
              :class="{ 'au-item--lead': page === 1 && index === 0 }"
              :to="`/posts/${post.slug}`"
            >
              <span class="au-item__main">
                <span class="au-item__title">{{ post.title }}</span>
                <span v-if="post.summary" class="au-item__summary">{{ post.summary }}</span>
                <span class="au-item__meta">
                  <span v-if="post.is_pinned" class="au-flag au-flag--brand">
                    <IconPin :size="12" :stroke="1.7" />置顶
                  </span>
                  <span v-for="tag in post.tags.slice(0, 3)" :key="tag.id" class="au-flag">#{{ tag.name }}</span>
                  <span class="au-meta-item"><IconClock :size="14" />{{ readingLabel(post.reading_min) }}</span>
                  <span v-if="post.view_count > 0" class="au-meta-item">
                    <IconEye :size="14" />{{ formatNumber(post.view_count) }}
                  </span>
                  <span v-if="post.like_count > 0" class="au-meta-item">
                    <IconHeart :size="14" />{{ formatNumber(post.like_count) }}
                  </span>
                  <time v-if="post.published_at" class="au-meta-item" :datetime="post.published_at">
                    {{ formatDate(post.published_at) }}
                  </time>
                </span>
              </span>
              <span v-if="post.cover_url" class="au-item__thumb">
                <img
                  :src="post.cover_url"
                  alt=""
                  width="320"
                  height="200"
                  loading="lazy"
                  decoding="async"
                />
              </span>
            </RouterLink>
          </li>
        </ol>

        <div v-else class="empty-state">
          <p class="empty-state__title">还没有发布任何文章</p>
        </div>

        <Pagination
          v-if="pages > 1"
          :page="page"
          :pages="pages"
          :total="total"
          @update:page="changePage"
        />
        <PostActions v-if="posts.length" :posts="posts" @random="onRandom" @like-change="onLikeChange" />
      </div>
    </section>

    <section v-if="hasBento" class="shell shell--content au-bento">
      <section v-if="topTags.length" class="au-tile">
        <header class="au-tile__head">
          <h3>标签</h3>
          <RouterLink to="/tags" class="au-tile__more">全部 →</RouterLink>
        </header>
        <div class="au-tagcloud">
          <RouterLink
            v-for="tag in topTags"
            :key="tag.id"
            :to="`/tags/${tag.slug}`"
            class="au-tag"
          >
            {{ tag.name }}<span>{{ tag.post_count ?? 0 }}</span>
          </RouterLink>
        </div>
      </section>

      <section v-if="recentMonths.length" class="au-tile">
        <header class="au-tile__head">
          <h3>时间线</h3>
          <RouterLink to="/archive" class="au-tile__more">归档 →</RouterLink>
        </header>
        <div class="au-tl">
          <RouterLink
            v-for="item in recentMonths"
            :key="`${item.year}-${item.month}`"
            to="/archive"
            class="au-tl__row"
          >
            <span>{{ item.year }} 年 {{ item.month }} 月</span>
            <span>{{ item.count }} 篇</span>
          </RouterLink>
        </div>
      </section>

      <section v-if="showFilesTile" class="au-tile">
        <header class="au-tile__head">
          <h3>公开资源</h3>
          <span v-if="filesPreview.length" class="au-tile__more">{{ fileTotal }} 个文件</span>
          <RouterLink v-else to="/admin/drive" class="au-tile__more">去后台开放 →</RouterLink>
        </header>
        <div v-if="filesPreview.length">
          <div v-for="file in filesPreview" :key="file.id" class="au-file">
            <span class="au-file__icon">
              <img
                v-if="file.is_image"
                :src="previewUrl(file)"
                alt=""
                loading="lazy"
                decoding="async"
              />
              <DriveFileIcon v-else :ext="file.ext" :mime="file.mime_type" :size="20" />
            </span>
            <span class="au-file__body">
              <span class="au-file__name">{{ file.filename }}</span>
              <span class="au-file__meta">
                {{ formatBytes(file.size_bytes) }} · {{ fromNow(file.created_at) }}
              </span>
            </span>
            <!--
              下载只由这个按钮触发：卡片本身不是链接，免得路人随手点一下
              标题就把文件拉了下来。接口默认 Content-Disposition: attachment，
              并自己累加下载次数。
            -->
            <a class="au-file__dl" :href="file.url" :download="file.filename">下载</a>
          </div>
        </div>
        <p v-else class="au-tile__empty">在后台网盘里打开「对外开放」的文件会出现在这里。</p>
      </section>
    </section>
  </PageShell>
</template>

<style scoped>
.au-skel {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px 24px;
  border-top: 1px solid var(--au-line);
}
.au-skel:first-child {
  border-top: 0;
}
.au-skel .skeleton {
  border-radius: 4px;
}
.au-skel__title {
  height: 20px;
  width: 42%;
}
.au-skel__line {
  height: 14px;
  width: 86%;
}
.au-skel__meta {
  height: 12px;
  width: 30%;
}
@media (max-width: 640px) {
  .au-skel {
    padding: 16px;
  }
  .au-skel__title {
    width: 72%;
  }
}
</style>
