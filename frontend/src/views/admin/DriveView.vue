<script setup lang="ts">
import { computed, ref } from 'vue'
import { ProgressIndicator, ProgressRoot } from 'reka-ui'

import { driveApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { DriveFile, DriveStats } from '@/api/types'
import AppInput from '@/components/AppInput.vue'
import AppModal from '@/components/AppModal.vue'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppSwitch from '@/components/AppSwitch.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DriveFileIcon from '@/components/DriveFileIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle, copyText } from '@/utils/dom'
import { formatBytes, formatDateTime } from '@/utils/format'

const toast = useToastStore()

const items = ref<DriveFile[]>([])
const stats = ref<DriveStats | null>(null)
const loading = ref(true)
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const query = ref('')
const searchText = ref('')
const visibility = ref<'all' | 'public' | 'private'>('all')

// 上传：拖拽/点击 + 进度 + “上传后即公开”
const uploadOpen = ref(false)
const uploadPublic = ref(false)
const uploading = ref(false)
const uploadProgress = ref(0)
const uploadName = ref('')
const dragOver = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

// 编辑 / 删除
const editOpen = ref(false)
const editing = ref<DriveFile | null>(null)
const editName = ref('')
const editRemark = ref('')
const saving = ref(false)
const confirmOpen = ref(false)
const removing = ref<DriveFile | null>(null)
const working = ref(false)

const FILTERS: { label: string; value: 'all' | 'public' | 'private' }[] = [
  { label: '全部', value: 'all' },
  { label: '已公开', value: 'public' },
  { label: '私有', value: 'private' },
]

const uploadLimit = computed(() => stats.value?.max_upload_mb ?? 512)

async function load(): Promise<void> {
  loading.value = true
  try {
    const [list, usage] = await Promise.all([
      driveApi.adminList({
        page: page.value,
        size: 20,
        q: query.value || undefined,
        visibility: visibility.value === 'all' ? undefined : visibility.value,
      }),
      driveApi.stats(),
    ])
    items.value = list.items
    pages.value = list.meta.pages
    total.value = list.meta.total
    stats.value = usage
  } catch (error) {
    toast.error(errorMessage(error, '网盘加载失败'))
  } finally {
    loading.value = false
  }
}

function applyFilter(value: 'all' | 'public' | 'private'): void {
  visibility.value = value
  page.value = 1
  void load()
}

function submitSearch(): void {
  query.value = searchText.value.trim()
  page.value = 1
  void load()
}

function openPicker(): void {
  fileInput.value?.click()
}

async function uploadFiles(files: FileList | File[]): Promise<void> {
  const list = Array.from(files)
  if (!list.length) return
  uploading.value = true
  let ok = 0
  try {
    for (const file of list) {
      if (file.size > uploadLimit.value * 1024 * 1024) {
        toast.error(`「${file.name}」超过 ${uploadLimit.value}MB 上限，已跳过`)
        continue
      }
      uploadName.value = file.name
      uploadProgress.value = 0
      try {
        await driveApi.upload(file, {
          isPublic: uploadPublic.value,
          onProgress: (percent) => {
            uploadProgress.value = percent
          },
        })
        ok += 1
      } catch (error) {
        toast.error(errorMessage(error, `「${file.name}」上传失败`))
      }
    }
    if (ok) {
      toast.success(`已上传 ${ok} 个文件`)
      uploadOpen.value = false
      await load()
    }
  } finally {
    uploading.value = false
    uploadName.value = ''
    uploadProgress.value = 0
  }
}

function onFileChange(event: Event): void {
  const input = event.target as HTMLInputElement
  if (input.files) void uploadFiles(input.files)
  input.value = ''
}

function onDrop(event: DragEvent): void {
  dragOver.value = false
  if (event.dataTransfer?.files) void uploadFiles(event.dataTransfer.files)
}

async function toggleShare(item: DriveFile, value: boolean): Promise<void> {
  const previous = item.is_public
  item.is_public = value // 乐观更新
  try {
    const updated = await driveApi.setShared(item.id, value)
    item.is_public = updated.is_public
    toast.success(value ? '已对外开放，路人可下载' : '已改为私有')
    if (visibility.value !== 'all') void load()
  } catch (error) {
    item.is_public = previous
    toast.error(errorMessage(error, '操作失败'))
  }
}

async function copyLink(item: DriveFile): Promise<void> {
  const url = new URL(item.url, window.location.origin).href
  const ok = await copyText(url)
  if (ok) toast.success('下载链接已复制')
  else toast.error('复制失败，请手动选择')
}

function openEdit(item: DriveFile): void {
  editing.value = item
  editName.value = item.filename
  editRemark.value = item.remark ?? ''
  editOpen.value = true
}

async function saveEdit(): Promise<void> {
  if (!editing.value || !editName.value.trim()) return
  saving.value = true
  try {
    await driveApi.update(editing.value.id, {
      filename: editName.value.trim(),
      remark: editRemark.value.trim() || null,
    })
    toast.success('已保存')
    editOpen.value = false
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '保存失败'))
  } finally {
    saving.value = false
  }
}

function askDelete(item: DriveFile): void {
  removing.value = item
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!removing.value) return
  working.value = true
  try {
    await driveApi.remove(removing.value.id)
    toast.success('已删除')
    confirmOpen.value = false
    removing.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    working.value = false
  }
}

applyDocumentTitle('网盘')
void load()
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">网盘</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">
          {{ stats?.file_count ?? 0 }} 个文件 · 已用 {{ formatBytes(stats?.total_bytes ?? 0) }} · 单文件上限 {{ uploadLimit }}MB
        </p>
      </div>
      <button class="btn btn--sm" type="button" @click="uploadOpen = true">上传文件</button>
    </header>

    <div v-if="stats && stats.file_count" class="drive-stats">
      <div class="drive-stat">
        <span class="drive-stat__value">{{ formatBytes(stats.total_bytes) }}</span>
        <span class="drive-stat__label t-caption c-tertiary">占用空间</span>
      </div>
      <div class="drive-stat">
        <span class="drive-stat__value">{{ stats.public_count }}</span>
        <span class="drive-stat__label t-caption c-tertiary">对外开放</span>
      </div>
      <div class="drive-stat">
        <span class="drive-stat__value">{{ formatBytes(stats.public_bytes) }}</span>
        <span class="drive-stat__label t-caption c-tertiary">开放占用</span>
      </div>
    </div>

    <div class="filter-bar">
      <div class="filter-chips">
        <button
          v-for="filter in FILTERS"
          :key="filter.value"
          class="filter-chip"
          :class="{ 'is-active': visibility === filter.value }"
          type="button"
          @click="applyFilter(filter.value)"
        >
          {{ filter.label }}
        </button>
      </div>
      <form class="filter-search" @submit.prevent="submitSearch">
        <input v-model="searchText" class="input" type="search" placeholder="搜索文件名或备注" aria-label="搜索文件" />
      </form>
    </div>

    <AppSkeleton v-if="loading" :rows="5" />

    <EmptyState
      v-else-if="!items.length"
      title="这里还没有文件"
      description="上传文件后，可以逐个设置是否对外开放。"
    >
      <button class="btn btn--sm" type="button" @click="uploadOpen = true">上传文件</button>
    </EmptyState>

    <div v-else class="admin-panel">
      <div class="admin-panel__body" style="padding: 0">
        <table class="data-table">
          <thead>
            <tr>
              <th>文件</th>
              <th>大小</th>
              <th>对外开放</th>
              <th>下载</th>
              <th>上传时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.id">
              <td>
                <div class="drive-name">
                  <DriveFileIcon :ext="item.ext" :mime="item.mime_type" :size="30" />
                  <div class="drive-name__text">
                    <a class="data-table__title" :href="item.url" target="_blank" rel="noopener">{{ item.filename }}</a>
                    <span v-if="item.remark" class="t-caption c-tertiary">{{ item.remark }}</span>
                  </div>
                </div>
              </td>
              <td class="t-caption c-tertiary">{{ formatBytes(item.size_bytes) }}</td>
              <td>
                <AppSwitch
                  :model-value="item.is_public"
                  :disabled="uploading"
                  :label="item.is_public ? '公开' : '私有'"
                  @update:model-value="(v) => toggleShare(item, v)"
                />
              </td>
              <td class="t-caption c-tertiary">{{ item.download_count }}</td>
              <td class="t-caption c-tertiary">{{ formatDateTime(item.created_at) }}</td>
              <td>
                <div class="drive-actions">
                  <button class="link-btn" type="button" @click="copyLink(item)">复制链接</button>
                  <button class="link-btn" type="button" @click="openEdit(item)">编辑</button>
                  <button class="link-btn link-btn--danger" type="button" @click="askDelete(item)">删除</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <Pagination
      v-if="pages > 1"
      :page="page"
      :pages="pages"
      :total="total"
      @update:page="(next: number) => { page = next; load() }"
    />

    <!-- 上传弹窗 -->
    <AppModal v-model:open="uploadOpen" title="上传文件">
      <div class="drive-upload">
        <div
          class="upload-zone"
          :class="{ 'is-dragging': dragOver }"
          @click="openPicker"
          @dragover.prevent="dragOver = true"
          @dragleave.prevent="dragOver = false"
          @drop.prevent="onDrop"
        >
          <p class="t-body">把文件拖到这里，或点击选择</p>
          <p class="t-caption c-tertiary">单个文件不超过 {{ uploadLimit }}MB · 可一次选多个</p>
        </div>
        <input ref="fileInput" class="sr-only" type="file" multiple @change="onFileChange" />

        <div class="drive-upload__options">
          <AppSwitch v-model="uploadPublic" label="上传后即对外开放" description="关闭时只有登录用户能下载" />
        </div>

        <div v-if="uploading" class="drive-upload__progress">
          <span class="t-caption c-tertiary">{{ uploadName }} · {{ uploadProgress }}%</span>
          <ProgressRoot
            :model-value="uploadProgress"
            :max="100"
            :get-value-label="(value: number | null | undefined) => `上传进度 ${Math.round(value ?? 0)}%`"
            class="progress-track"
          >
            <ProgressIndicator class="progress-fill" :style="{ width: `${uploadProgress}%` }" />
          </ProgressRoot>
        </div>
      </div>
    </AppModal>

    <!-- 编辑弹窗 -->
    <AppModal v-model:open="editOpen" title="编辑文件">
      <div class="stack stack-3" style="padding: 24px">
        <AppInput v-model="editName" label="文件名" :maxlength="200" />
        <AppInput v-model="editRemark" label="备注" :maxlength="255" placeholder="给这个文件写点说明（可选）" />
      </div>
      <template #footer>
        <button class="btn btn--ghost btn--sm" type="button" @click="editOpen = false">取消</button>
        <button class="btn btn--sm" type="button" :disabled="saving || !editName.trim()" @click="saveEdit">保存</button>
      </template>
    </AppModal>

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除文件"
      :message="`确定删除「${removing?.filename ?? ''}」吗？此操作不可恢复。`"
      confirm-label="删除"
      :loading="working"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.filter-chips {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.filter-chip {
  height: 28px;
  padding: 0 12px;
  border-radius: var(--r-pill);
  font-size: 13px;
  font-weight: 400;
  color: var(--c-ink-secondary);
  background: var(--c-surface);
  transition: background var(--d-fast) var(--ease), color var(--d-fast) var(--ease);
}
.filter-chip:hover {
  color: var(--c-ink);
}
.filter-chip.is-active {
  background: var(--c-ink);
  color: var(--c-bg);
}
.filter-search .input {
  height: 32px;
  width: 200px;
  font-size: 13px;
}
.drive-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}
.drive-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 20px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
}
.drive-stat__value {
  font-size: var(--fs-headline);
  font-weight: 700;
  letter-spacing: var(--ls-headline);
  line-height: var(--lh-headline);
}
.drive-name {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.drive-name__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.drive-actions {
  display: flex;
  gap: 10px;
  white-space: nowrap;
}
.drive-upload {
  padding: 24px;
}
.upload-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: var(--s-5) var(--s-4);
  border-radius: var(--r-md);
  background: var(--c-bg-alt);
  border: 1px dashed var(--c-hairline);
  text-align: center;
  cursor: pointer;
  transition: border-color var(--d-fast) var(--ease), background var(--d-fast) var(--ease);
}
.upload-zone.is-dragging {
  border-color: var(--c-accent);
  background: var(--c-accent-wash);
}
.drive-upload__options {
  margin-top: 20px;
}
.drive-upload__progress {
  margin-top: 16px;
}
.progress-track {
  height: 6px;
  margin-top: 6px;
  border-radius: var(--r-pill);
  background: var(--c-bg-alt);
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  border-radius: var(--r-pill);
  background: var(--c-btn);
  transition: width var(--d-fast) var(--ease);
}

@media (max-width: 734px) {
  .drive-stats {
    grid-template-columns: 1fr;
    gap: 12px;
  }
}
</style>
