<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { backupApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { BackupEntry, BackupInclude, BackupOverview } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppSwitch from '@/components/AppSwitch.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { formatBytes, formatDateTime, fromNow } from '@/utils/format'

const toast = useToastStore()

const overview = ref<BackupOverview | null>(null)
const loading = ref(true)
const packing = ref(false)
const removing = ref<BackupEntry | null>(null)
const confirmOpen = ref(false)
const deleting = ref(false)

/** 默认全选：迁移到别家服务器时，图片和网盘文件往往比数据库本身还重要。 */
const includeMedia = ref(true)
const includeDrive = ref(true)

const items = computed(() => overview.value?.items ?? [])
const totalBytes = computed(() => items.value.reduce((sum, item) => sum + item.size_bytes, 0))

const INCLUDE_LABEL: Record<BackupInclude, string> = {
  database: '数据库',
  media: '图片',
  drive: '网盘',
}

async function load(): Promise<void> {
  loading.value = true
  try {
    overview.value = await backupApi.list()
  } catch (error) {
    toast.error(errorMessage(error, '备份列表加载失败'))
  } finally {
    loading.value = false
  }
}

async function packNow(): Promise<void> {
  if (packing.value) return
  packing.value = true
  try {
    const created = await backupApi.create({
      include_media: includeMedia.value,
      include_drive: includeDrive.value,
    })
    const parts = created.includes.map((key) => INCLUDE_LABEL[key]).join(' + ')
    toast.success(`打包完成：${parts} · ${formatBytes(created.size_bytes)}`)
    // 服务器没装 mysqldump 之类的降级提示不该吞掉，逐条弹出来。
    for (const warning of created.warnings) toast.info(warning)
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '打包失败'))
  } finally {
    packing.value = false
  }
}

function askDelete(item: BackupEntry): void {
  removing.value = item
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!removing.value) return
  deleting.value = true
  try {
    await backupApi.remove(removing.value.filename)
    toast.success('已删除备份')
    confirmOpen.value = false
    removing.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    deleting.value = false
  }
}

const downloading = ref<string | null>(null)

/**
 * 备份走 axios 拿 Blob 再触发保存。
 * access token 只存在内存里，`<a href="/api/v1/admin/backup/xxx">` 带不上
 * Authorization 头，浏览器直接请求只会拿到 401，所以不能直链下载。
 */
async function download(item: BackupEntry): Promise<void> {
  if (downloading.value) return
  downloading.value = item.filename
  try {
    const blob = await backupApi.download(item.filename)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = item.filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    // 立刻 revoke 会让部分浏览器的下载中途断流，留一拍再释放。
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
    toast.success(`已开始下载 ${item.filename}`)
  } catch (error) {
    toast.error(errorMessage(error, '下载失败'))
  } finally {
    downloading.value = null
  }
}

function describeIncludes(includes: BackupInclude[]): string {
  if (!includes.length) return '内容未知'
  return includes.map((key) => INCLUDE_LABEL[key]).join(' + ')
}

applyDocumentTitle('备份')
onMounted(load)
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">备份</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">
          一键把数据库和上传的文件打成一个 zip，换服务器时下载带走即可
        </p>
      </div>
      <button class="btn btn--sm" type="button" :disabled="packing || loading" @click="packNow">
        {{ packing ? '正在打包…' : '一键打包' }}
      </button>
    </header>

    <AppSkeleton v-if="loading" :rows="4" />

    <template v-else-if="overview">
      <div class="backup-stats">
        <div class="backup-stat">
          <span class="backup-stat__value">{{ overview.database }}</span>
          <span class="backup-stat__label t-caption c-tertiary">数据库</span>
        </div>
        <div class="backup-stat">
          <span class="backup-stat__value">{{ items.length }}</span>
          <span class="backup-stat__label t-caption c-tertiary">已有备份</span>
        </div>
        <div class="backup-stat">
          <span class="backup-stat__value">{{ formatBytes(totalBytes) }}</span>
          <span class="backup-stat__label t-caption c-tertiary">占用空间</span>
        </div>
        <div class="backup-stat">
          <span class="backup-stat__value">{{ formatBytes(overview.media_bytes) }}</span>
          <span class="backup-stat__label t-caption c-tertiary">图片</span>
        </div>
        <div class="backup-stat">
          <span class="backup-stat__value">{{ formatBytes(overview.drive_bytes) }}</span>
          <span class="backup-stat__label t-caption c-tertiary">网盘</span>
        </div>
      </div>

      <section class="admin-panel">
        <header class="admin-panel__head">
          <h2>打包内容</h2>
          <span class="t-caption c-tertiary">{{ overview.keep }} 份滚动保留</span>
        </header>
        <div class="admin-panel__body stack stack-3">
          <p class="t-caption c-secondary">
            数据库每次都会打包（<code>{{ overview.database }}</code>），
            图片和网盘目录可以按需勾选。包内附 <code>manifest.json</code>（各表行数）
            和 <code>env.example</code>（新服务器重建配置用），<strong>不含 .env</strong>，密码不会跟着走。
          </p>
          <AppSwitch
            v-model="includeMedia"
            label="包含图片（媒体库）"
            :description="`${formatBytes(overview.media_bytes)}，文章封面与正文插图`"
          />
          <AppSwitch
            v-model="includeDrive"
            label="包含网盘文件"
            :description="`${formatBytes(overview.drive_bytes)}，对外开放的下载资源`"
          />
          <p v-if="!overview.mysqldump" class="backup-warn">
            服务器上没有 mysqldump，将改用 Python 兜底导出：表结构和数据都在，
            但不含存储过程与触发器（本博客用不到）。
          </p>
          <p class="t-caption c-tertiary">存放位置：<code>{{ overview.root }}</code></p>
        </div>
      </section>

      <EmptyState
        v-if="!items.length"
        title="还没有备份"
        description="点右上角「一键打包」，几十秒就能生成第一份。"
      >
        <button class="btn btn--sm" type="button" :disabled="packing" @click="packNow">
          一键打包
        </button>
      </EmptyState>

      <div v-else class="admin-panel">
        <div class="admin-panel__body" style="padding: 0">
          <table class="data-table">
            <thead>
              <tr>
                <th>备份文件</th>
                <th>内容</th>
                <th>大小</th>
                <th>生成时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.filename">
                <td>
                  <span class="data-table__title">{{ item.filename }}</span>
                  <span class="t-caption c-tertiary">{{ fromNow(item.created_at) }}</span>
                </td>
                <td class="t-caption c-tertiary">{{ describeIncludes(item.includes) }}</td>
                <td class="t-caption c-tertiary">{{ formatBytes(item.size_bytes) }}</td>
                <td class="t-caption c-tertiary">{{ formatDateTime(item.created_at) }}</td>
                <td>
                  <div class="backup-actions">
                    <button
                      class="link-btn"
                      type="button"
                      :disabled="downloading === item.filename"
                      @click="download(item)"
                    >
                      {{ downloading === item.filename ? '下载中…' : '下载' }}
                    </button>
                    <button class="link-btn link-btn--danger" type="button" @click="askDelete(item)">
                      删除
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除备份"
      :message="`确定删除「${removing?.filename ?? ''}」吗？此操作不可恢复。`"
      confirm-label="删除"
      :loading="deleting"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.backup-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 12px;
  margin-bottom: var(--s-3);
}
.backup-stat {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px;
  border-radius: var(--r-md);
  background: var(--c-surface);
  box-shadow: var(--shadow-card);
}
.backup-stat__value {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.01em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.backup-stat__label {
  font-size: 13px;
}
.backup-warn {
  padding: 10px 12px;
  border-radius: var(--r-sm);
  background: var(--c-warn-soft, rgba(255, 159, 10, 0.12));
  color: var(--c-warn, #b26a00);
  font-size: 13px;
  line-height: 1.6;
}
.backup-actions {
  display: flex;
  gap: 10px;
}
</style>
