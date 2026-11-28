<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'

import { postsApi, tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { PostPayload, PostStatus, Tag } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import AppCheckbox from '@/components/AppCheckbox.vue'
import AppSelect from '@/components/AppSelect.vue'
import CoverPlaceholder from '@/components/CoverPlaceholder.vue'
import MarkdownEditor from '@/components/MarkdownEditor.vue'
import MediaPicker from '@/components/MediaPicker.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { fromLocalInput, toLocalInput } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const postId = computed(() => Number(route.params.id) || 0)
const isNew = computed(() => postId.value === 0)

const form = reactive<{
  title: string
  slug: string
  summary: string
  content_md: string
  cover_url: string
  status: PostStatus
  is_pinned: boolean
  sort_weight: number
  published_at: string
  tags: string[]
}>({
  title: '',
  slug: '',
  summary: '',
  content_md: '',
  cover_url: '',
  status: 'draft',
  is_pinned: false,
  sort_weight: 0,
  published_at: '',
  tags: [],
})

const loading = ref(true)
const saving = ref(false)
const dirty = ref(false)
const lastSaved = ref<Date | null>(null)
const allTags = ref<Tag[]>([])
const tagDraft = ref('')
const pickerOpen = ref(false)
const leaveOpen = ref(false)
const pendingLeave = ref<null | (() => void)>(null)
const autoSaveTimer = ref<number | null>(null)

const heading = computed(() => (isNew.value ? '写文章' : '编辑文章'))
const STATUS_LABELS: Record<PostStatus, string> = {
  draft: '草稿',
  scheduled: '定时',
  published: '已发布',
}
const STATUS_OPTIONS = (Object.keys(STATUS_LABELS) as PostStatus[]).map((value) => ({
  value,
  label: STATUS_LABELS[value],
}))
const statusLabel = computed(() => STATUS_LABELS[form.status])

function onStatusChange(value: string | number | null): void {
  if (typeof value !== 'string') return
  form.status = value as PostStatus
  markDirty()
}

function markDirty(): void {
  dirty.value = true
}

function snapshot(): PostPayload {
  return {
    title: form.title.trim(),
    slug: form.slug.trim() || null,
    summary: form.summary.trim() || null,
    content_md: form.content_md,
    cover_url: form.cover_url.trim() || null,
    status: form.status,
    is_pinned: form.is_pinned,
    sort_weight: Number(form.sort_weight) || 0,
    tags: form.tags,
    published_at: fromLocalInput(form.published_at),
  }
}

function hydrate(data: {
  title: string
  slug: string
  summary: string | null
  content_md?: string | null
  cover_url: string | null
  status: PostStatus
  is_pinned: boolean
  sort_weight: number
  published_at: string | null
  tags: Tag[]
}): void {
  form.title = data.title
  form.slug = data.slug
  form.summary = data.summary ?? ''
  form.content_md = data.content_md ?? ''
  form.cover_url = data.cover_url ?? ''
  form.status = data.status
  form.is_pinned = data.is_pinned
  form.sort_weight = data.sort_weight
  form.published_at = toLocalInput(data.published_at)
  form.tags = data.tags.map((tag) => tag.name)
  dirty.value = false
}

async function load(): Promise<void> {
  loading.value = true
  try {
    allTags.value = await tagsApi.list()
    if (!isNew.value) {
      const data = await postsApi.byId(postId.value)
      hydrate(data)
    }
  } catch (error) {
    toast.error(errorMessage(error, '文章加载失败'))
  } finally {
    loading.value = false
  }
}

async function persist(options: { silent?: boolean; publish?: boolean } = {}): Promise<boolean> {
  if (!form.title.trim()) {
    toast.error('请先填写标题')
    return false
  }
  if (!form.content_md.trim()) {
    toast.error('正文不能为空')
    return false
  }
  if (options.publish) form.status = 'published'
  saving.value = true
  try {
    const payload = snapshot()
    const saved = isNew.value
      ? await postsApi.create(payload)
      : await postsApi.update(postId.value, payload)
    dirty.value = false
    lastSaved.value = new Date()
    if (isNew.value) {
      await router.replace(`/admin/posts/${saved.id}/edit`)
    }
    if (!options.silent) {
      toast.success(options.publish ? '已发布' : '已保存')
    }
    return true
  } catch (error) {
    if (!options.silent) toast.error(errorMessage(error, '保存失败'))
    return false
  } finally {
    saving.value = false
  }
}

function addTag(): void {
  const name = tagDraft.value.trim()
  if (!name) return
  if (!form.tags.includes(name)) form.tags.push(name)
  tagDraft.value = ''
  markDirty()
}

function removeTag(name: string): void {
  form.tags = form.tags.filter((tag) => tag !== name)
  markDirty()
}

function insertCover(url: string): void {
  form.cover_url = url
  markDirty()
}

function startAutoSave(): void {
  autoSaveTimer.value = window.setInterval(() => {
    if (dirty.value && !saving.value) void persist({ silent: true })
  }, 30000)
}

onMounted(async () => {
  applyDocumentTitle(heading.value)
  await load()
  startAutoSave()
})

onBeforeUnmount(() => {
  if (autoSaveTimer.value) window.clearInterval(autoSaveTimer.value)
})

onBeforeRouteLeave((_to, _from, next) => {
  if (!dirty.value) {
    next()
    return
  }
  pendingLeave.value = () => next()
  leaveOpen.value = true
})

function confirmLeave(): void {
  dirty.value = false
  leaveOpen.value = false
  pendingLeave.value?.()
  pendingLeave.value = null
}
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">{{ heading }}</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">
          {{ statusLabel }}
          <template v-if="lastSaved"> · 上次保存 {{ lastSaved.toLocaleTimeString('zh-CN') }}</template>
          <template v-else-if="dirty"> · 有未保存的修改</template>
        </p>
      </div>
      <div class="row" style="gap: 8px">
        <button class="btn btn--ghost btn--sm" type="button" :disabled="saving" @click="persist()">
          保存
        </button>
        <button class="btn btn--sm" type="button" :disabled="saving" @click="persist({ publish: true })">
          {{ saving ? '保存中…' : '发布' }}
        </button>
      </div>
    </header>

    <div v-if="loading" class="t-caption c-tertiary">加载中…</div>

    <div v-else class="editor-grid">
      <div class="stack">
        <div class="editor-title-field">
          <input
            v-model="form.title"
            class="editor-title-input"
            type="text"
            placeholder="文章标题"
            maxlength="255"
            aria-label="文章标题"
            @input="markDirty"
          />
          <div class="editor-slug">
            <span class="c-tertiary">/posts/</span>
            <input
              v-model="form.slug"
              class="editor-slug-input"
              type="text"
              placeholder="留空自动生成"
              aria-label="文章 slug"
              @input="markDirty"
            />
          </div>
        </div>

        <MarkdownEditor
          v-model="form.content_md"
          @update:model-value="markDirty"
          @save="persist()"
          @publish="persist({ publish: true })"
          @dirty="markDirty"
        />

        <div class="field">
          <label class="field__label" for="post-summary">摘要</label>
          <textarea
            id="post-summary"
            v-model="form.summary"
            class="textarea"
            rows="3"
            maxlength="500"
            placeholder="留空则自动截取正文前 160 字"
            @input="markDirty"
          />
        </div>
      </div>

      <aside class="stack editor-aside">
        <section class="admin-panel">
          <header class="admin-panel__head"><h2>发布</h2></header>
          <div class="admin-panel__body stack-2">
            <div class="field">
              <span class="field__label">状态</span>
              <AppSelect
                id="post-status"
                label="状态"
                :model-value="form.status"
                :options="STATUS_OPTIONS"
                @update:model-value="onStatusChange"
              />
            </div>
            <div class="field">
              <label class="field__label" for="post-published-at">
                发布时间{{ form.status === 'scheduled' ? '（必须晚于现在）' : '' }}
              </label>
              <input
                id="post-published-at"
                v-model="form.published_at"
                class="input"
                type="datetime-local"
                @change="markDirty"
              />
            </div>
            <div class="check-cell">
              <AppCheckbox
                v-model="form.is_pinned"
                label="置顶"
                @update:model-value="markDirty"
              />
            </div>
            <div class="field">
              <label class="field__label" for="post-weight">排序权重（越大越靠前）</label>
              <input
                id="post-weight"
                v-model.number="form.sort_weight"
                class="input"
                type="number"
                @input="markDirty"
              />
            </div>
          </div>
        </section>

        <section class="admin-panel">
          <header class="admin-panel__head"><h2>封面</h2></header>
          <div class="admin-panel__body stack-2">
            <img v-if="form.cover_url" :src="form.cover_url" alt="封面预览" class="cover-preview" />
            <!-- 没有封面时预览的就是前台会看到的渐变占位符，省得作者猜 -->
            <div v-else class="cover-fallback">
              <CoverPlaceholder :seed="form.slug || form.title" :glyph="form.title" radius="sm" />
              <p class="cover-fallback__note">未设置封面时自动使用渐变占位图</p>
            </div>
            <div class="row" style="gap: 8px">
              <button class="btn btn--ghost btn--sm" type="button" @click="pickerOpen = true">
                选择图片
              </button>
              <button
                v-if="form.cover_url"
                class="link-btn link-btn--danger"
                type="button"
                @click="form.cover_url = ''; markDirty()"
              >
                移除
              </button>
            </div>
          </div>
        </section>

        <section class="admin-panel">
          <header class="admin-panel__head"><h2>标签</h2></header>
          <div class="admin-panel__body stack-2">
            <div class="tag-cloud">
              <button
                v-for="tag in form.tags"
                :key="tag"
                class="tag-pill is-active"
                type="button"
                @click="removeTag(tag)"
              >
                {{ tag }} ×
              </button>
              <span v-if="!form.tags.length" class="t-caption c-tertiary">还没有标签</span>
            </div>
            <form class="row" style="gap: 6px" @submit.prevent="addTag">
              <input
                v-model="tagDraft"
                class="input"
                type="text"
                list="tag-options"
                placeholder="添加标签后回车"
                aria-label="添加标签"
              />
              <datalist id="tag-options">
                <option v-for="tag in allTags" :key="tag.id" :value="tag.name" />
              </datalist>
              <button class="btn btn--ghost btn--sm" type="submit">添加</button>
            </form>
          </div>
        </section>
      </aside>
    </div>

    <MediaPicker v-model:open="pickerOpen" @picked="insertCover" />

    <AppModal v-model:open="leaveOpen" title="有未保存的修改">
      <p class="t-body c-secondary">离开这个页面会丢掉还没保存的内容。</p>
      <template #footer>
        <button class="btn btn--ghost btn--sm" type="button" @click="leaveOpen = false">继续编辑</button>
        <button class="btn btn--danger btn--sm" type="button" @click="confirmLeave">放弃修改</button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.editor-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: 20px;
  align-items: start;
}
.editor-aside {
  position: sticky;
  top: 68px;
}
.editor-title-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 18px 20px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
}
.editor-title-input {
  width: 100%;
  border: none;
  background: transparent;
  font-family: var(--font-display);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.012em;
  line-height: 1.2;
}
.editor-title-input:focus {
  outline: none;
  border-radius: var(--r-sm);
  box-shadow: var(--focus-ring);
}
.editor-slug {
  display: flex;
  align-items: center;
  font-size: 13px;
  font-family: var(--font-mono);
}
.editor-slug-input {
  flex: 1;
  border: none;
  background: transparent;
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--c-ink-secondary);
}
.editor-slug-input:focus {
  outline: none;
  border-radius: 6px;
  box-shadow: var(--focus-ring);
}
.cover-preview {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: var(--r-sm);
}
.cover-fallback__note {
  margin-top: var(--s-1);
  font-size: 13px;
  color: var(--c-ink-muted);
}
.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.check-cell {
  display: flex;
  align-items: center;
  height: 36px;
}
@media (max-width: 1100px) {
  .editor-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .editor-aside {
    position: static;
  }
}
</style>
