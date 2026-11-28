<script setup lang="ts">
import { computed, ref } from 'vue'

import { errorMessage } from '@/api/http'
import { mediaApi } from '@/api'
import type { Media } from '@/api/types'
import { useToastStore } from '@/stores/toast'
import AppButton from './AppButton.vue'
import AppModal from './AppModal.vue'
import AppSkeleton from './AppSkeleton.vue'
import EmptyState from './EmptyState.vue'

/**
 * Drag-and-drop / paste / pick uploader.  Images are transcoded to WebP
 * server-side; this component only enforces the 10MB client-side pre-check.
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    multiple?: boolean
    /** Emitted after a successful upload (pick mode only). */
    returnMode?: boolean
  }>(),
  { multiple: false, returnMode: false },
)

const emit = defineEmits<{
  'update:open': [boolean]
  selected: [media: Media]
  picked: [url: string]
  uploaded: []
}>()

const LIMIT = 10 * 1024 * 1024
const ACCEPT = 'image/png,image/jpeg,image/webp,image/gif,image/bmp'

const toast = useToastStore()
const items = ref<Media[]>([])
const loading = ref(false)
const uploading = ref(false)
const progress = ref(0)
const dragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const selected = computed(() => items.value[0] ?? null)

async function load(): Promise<void> {
  loading.value = true
  try {
    const page = await mediaApi.list({ page: 1, size: 60, mime: 'image/' })
    items.value = page.items
  } catch (error) {
    toast.error(errorMessage(error, '媒体库加载失败'))
  } finally {
    loading.value = false
  }
}

async function uploadFiles(files: FileList | File[] | null): Promise<void> {
  if (!files || !files.length) return
  const list = Array.from(files)
  for (const file of list) {
    if (!file.type.startsWith('image/')) {
      toast.error(`${file.name} 不是图片`)
      continue
    }
    if (file.size > LIMIT) {
      toast.error(`${file.name} 超过 10MB`)
      continue
    }
    uploading.value = true
    progress.value = 0
    try {
      const media = await mediaApi.upload(file, (value) => (progress.value = value))
      items.value = [media, ...items.value]
      emit('uploaded')
      if (props.returnMode) {
        emit('picked', media.url)
        emit('update:open', false)
      }
      toast.success('上传成功')
    } catch (error) {
      toast.error(errorMessage(error, '上传失败'))
    } finally {
      uploading.value = false
      progress.value = 0
    }
  }
  if (fileInput.value) fileInput.value.value = ''
}

function onDrop(event: DragEvent): void {
  dragging.value = false
  void uploadFiles(event.dataTransfer?.files ?? null)
}

function pick(media: Media): void {
  if (props.returnMode) {
    emit('picked', media.url)
    emit('update:open', false)
    return
  }
  emit('selected', media)
}

function copyUrl(media: Media): void {
  void navigator.clipboard?.writeText(media.url)
  toast.success('图片地址已复制')
}

function onOpenChange(value: boolean): void {
  emit('update:open', value)
  if (value) void load()
}
</script>

<template>
  <AppModal :open="open" title="媒体库" wide @update:open="onOpenChange">
    <div class="stack stack-3">
      <div
        class="upload-zone"
        :class="{ 'is-dragging': dragging }"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInput"
          class="sr-only"
          type="file"
          :accept="ACCEPT"
          :multiple="multiple"
          @change="uploadFiles(($event.target as HTMLInputElement).files)"
        />
        <p class="t-callout c-secondary">拖拽图片到这里，或</p>
        <AppButton size="sm" variant="ghost" :loading="uploading" @click="fileInput?.click()">
          {{ uploading ? `上传中 ${progress}%` : '选择文件' }}
        </AppButton>
        <p class="t-caption c-tertiary">支持 PNG / JPEG / WebP / GIF / BMP，单张不超过 10MB，自动转 WebP</p>
      </div>

      <AppSkeleton v-if="loading" :rows="4" />
      <EmptyState v-else-if="items.length === 0" title="媒体库还是空的" description="上传第一张图片吧。" />
      <div v-else class="media-grid">
        <div
          v-for="media in items"
          :key="media.id"
          class="media-tile"
          :class="{ 'is-selected': selected?.id === media.id }"
          role="button"
          tabindex="0"
          :aria-label="media.filename"
          @click="pick(media)"
          @keydown.enter.prevent="pick(media)"
        >
          <img :src="media.thumb_url || media.url" :alt="media.filename" loading="lazy" />
          <div class="media-tile__bar">
            <span class="media-name">{{ media.filename }}</span>
            <button class="media-copy" type="button" @click.stop="copyUrl(media)">复制</button>
          </div>
        </div>
      </div>
    </div>
  </AppModal>
</template>

<style scoped>
.upload-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: var(--s-4);
  border-radius: var(--r-md);
  background: var(--c-bg-alt);
  border: 1px dashed var(--c-hairline);
  text-align: center;
  transition: border-color var(--d-fast) var(--ease), background var(--d-fast) var(--ease);
}
.upload-zone.is-dragging {
  border-color: var(--c-accent);
  background: var(--c-accent-wash);
}
.media-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.media-copy {
  color: var(--c-on-media);
  font-size: 13px;
  text-decoration: underline;
}
</style>
