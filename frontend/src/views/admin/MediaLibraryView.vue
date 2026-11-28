<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { mediaApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { Media } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import ImageUploader from '@/components/ImageUploader.vue'
import Pagination from '@/components/Pagination.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { copyText } from '@/utils/dom'
import { formatBytes, formatDateTime } from '@/utils/format'

const toast = useToastStore()

const items = ref<Media[]>([])
const loading = ref(true)
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const uploaderOpen = ref(false)
const preview = ref<Media | null>(null)
const confirmOpen = ref(false)
const target = ref<Media | null>(null)
const working = ref(false)

async function load(): Promise<void> {
  loading.value = true
  try {
    const data = await mediaApi.list({ page: page.value, size: 36 })
    items.value = data.items
    pages.value = data.meta.pages
    total.value = data.meta.total
  } catch (error) {
    toast.error(errorMessage(error, '媒体库加载失败'))
  } finally {
    loading.value = false
  }
}

async function copy(url: string): Promise<void> {
  const ok = await copyText(url)
  if (ok) toast.success('地址已复制')
  else toast.error('复制失败，请手动选择')
}

function askDelete(item: Media): void {
  target.value = item
  confirmOpen.value = true
}

async function confirmDelete(force = false): Promise<void> {
  if (!target.value) return
  working.value = true
  try {
    await mediaApi.remove(target.value.id, force)
    toast.success('已删除')
    confirmOpen.value = false
    target.value = null
    await load()
  } catch (error) {
    const message = errorMessage(error, '删除失败')
    if (message.includes('引用') || message.includes('使用')) {
      toast.error('这张图片正在被文章引用，确认删除？')
      return
    }
    toast.error(message)
  } finally {
    working.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('媒体库')
  void load()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">媒体库</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">共 {{ total }} 个文件 · 单张不超过 10MB</p>
      </div>
      <button class="btn btn--sm" type="button" @click="uploaderOpen = true">上传图片</button>
    </header>

    <AppSkeleton v-if="loading" :rows="4" />

    <EmptyState v-else-if="!items.length" title="媒体库是空的" description="上传图片后可以在这里复用。">
      <button class="btn btn--sm" type="button" @click="uploaderOpen = true">上传图片</button>
    </EmptyState>

    <div v-else class="media-grid">
      <figure
        v-for="item in items"
        :key="item.id"
        class="media-tile"
        @click="preview = item"
      >
        <img :src="item.thumb_url || item.url" :alt="item.filename" loading="lazy" />
        <figcaption class="media-tile__bar">
          <span class="media-tile__name">{{ item.filename }}</span>
          <span class="t-caption c-tertiary">{{ formatBytes(item.size_bytes) }}</span>
        </figcaption>
      </figure>
    </div>

    <Pagination
      v-if="pages > 1"
      :page="page"
      :pages="pages"
      :total="total"
      @update:page="(next: number) => { page = next; load() }"
    />

    <ImageUploader v-model:open="uploaderOpen" multiple @uploaded="load" />

    <div v-if="preview" class="modal-mask" @click.self="preview = null">
      <div class="media-preview">
        <img :src="preview.url" :alt="preview.filename" />
        <div class="media-preview__meta">
          <div class="stack-1">
            <strong class="t-callout">{{ preview.filename }}</strong>
            <span class="t-caption c-tertiary">
              {{ preview.width }}×{{ preview.height }} · {{ formatBytes(preview.size_bytes) }} ·
              {{ formatDateTime(preview.uploaded_at) }} · 引用 {{ preview.ref_count }} 次
            </span>
          </div>
          <div class="row" style="gap: 8px">
            <button class="btn btn--ghost btn--sm" type="button" @click="copy(preview.url)">复制地址</button>
            <button class="btn btn--danger btn--sm" type="button" @click="askDelete(preview!)">删除</button>
            <button class="btn btn--ghost btn--sm" type="button" @click="preview = null">关闭</button>
          </div>
        </div>
      </div>
    </div>

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除文件"
      :message="`确定删除「${target?.filename ?? ''}」吗？被引用的图片会显示为裂图。`"
      confirm-label="删除"
      :loading="working"
      @confirm="confirmDelete(true)"
    />
  </div>
</template>

<style scoped>
.media-preview {
  width: min(880px, calc(100vw - 48px));
  max-height: calc(100vh - 96px);
  overflow: auto;
  border-radius: var(--r-lg);
  background: var(--c-surface);
  box-shadow: var(--shadow-hover);
}
.media-preview img {
  width: 100%;
  border-radius: var(--r-lg) var(--r-lg) 0 0;
  background: var(--c-bg-alt);
}
.media-preview__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  flex-wrap: wrap;
}
</style>
