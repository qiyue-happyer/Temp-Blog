<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { siteApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { FriendLink, FriendLinkPayload } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppModal from '@/components/AppModal.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { initials } from '@/utils/format'

const toast = useToastStore()

const links = ref<FriendLink[]>([])
const loading = ref(true)
const working = ref(false)
const editOpen = ref(false)
const editing = ref<FriendLink | null>(null)
const confirmOpen = ref(false)
const target = ref<FriendLink | null>(null)

const form = reactive<FriendLinkPayload>({
  name: '',
  url: '',
  avatar: '',
  description: '',
  sort_weight: 0,
  is_visible: true,
})

function reset(): void {
  form.name = ''
  form.url = ''
  form.avatar = ''
  form.description = ''
  form.sort_weight = 0
  form.is_visible = true
}

function openCreate(): void {
  editing.value = null
  reset()
  editOpen.value = true
}

function openEdit(link: FriendLink): void {
  editing.value = link
  form.name = link.name
  form.url = link.url
  form.avatar = link.avatar ?? ''
  form.description = link.description ?? ''
  form.sort_weight = link.sort_weight
  form.is_visible = link.is_visible
  editOpen.value = true
}

async function submit(): Promise<void> {
  if (!form.name.trim() || !form.url.trim()) {
    toast.error('名称和网址都不能为空')
    return
  }
  working.value = true
  try {
    const payload: FriendLinkPayload = {
      name: form.name.trim(),
      url: form.url.trim(),
      avatar: form.avatar?.trim() || null,
      description: form.description?.trim() || null,
      sort_weight: Number(form.sort_weight) || 0,
      is_visible: form.is_visible,
    }
    if (editing.value) await siteApi.updateLink(editing.value.id, payload)
    else await siteApi.createLink(payload)
    toast.success(editing.value ? '已更新' : '已添加')
    editOpen.value = false
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '保存失败'))
  } finally {
    working.value = false
  }
}

function askDelete(link: FriendLink): void {
  target.value = link
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!target.value) return
  working.value = true
  try {
    await siteApi.removeLink(target.value.id)
    toast.success('已删除')
    confirmOpen.value = false
    target.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    working.value = false
  }
}

async function load(): Promise<void> {
  loading.value = true
  try {
    links.value = await siteApi.links(true)
  } catch (error) {
    toast.error(errorMessage(error, '友链加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('友链')
  void load()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">友链</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">{{ links.length }} 条友链</p>
      </div>
      <button class="btn btn--sm" type="button" @click="openCreate">添加友链</button>
    </header>

    <AppSkeleton v-if="loading" :rows="4" />

    <EmptyState v-else-if="!links.length" title="还没有友链" description="添加友链后会在 /links 页面展示。">
      <button class="btn btn--sm" type="button" @click="openCreate">添加友链</button>
    </EmptyState>

    <div v-else class="admin-panel">
      <table class="data-table">
        <thead>
          <tr>
            <th>站点</th>
            <th>网址</th>
            <th style="width: 80px">权重</th>
            <th style="width: 70px">可见</th>
            <th style="width: 110px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="link in links" :key="link.id">
            <td>
              <div class="link-cell">
                <span class="link-avatar">
                  <img v-if="link.avatar" :src="link.avatar" :alt="link.name" />
                  <template v-else>{{ initials(link.name) }}</template>
                </span>
                <div class="data-cell">
                  <span class="data-table__title">{{ link.name }}</span>
                  <span class="t-caption c-tertiary">{{ link.description || '—' }}</span>
                </div>
              </div>
            </td>
            <td class="t-caption c-tertiary">
              <a :href="link.url" target="_blank" rel="noopener">{{ link.url }}</a>
            </td>
            <td class="t-caption c-tertiary">{{ link.sort_weight }}</td>
            <td>
              <span class="badge" :class="link.is_visible ? 'badge--published' : 'badge--neutral'">
                {{ link.is_visible ? '显示' : '隐藏' }}
              </span>
            </td>
            <td>
              <div class="data-table__actions">
                <button class="link-btn" type="button" @click="openEdit(link)">编辑</button>
                <button class="link-btn link-btn--danger" type="button" @click="askDelete(link)">
                  删除
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppModal v-model:open="editOpen" :title="editing ? '编辑友链' : '添加友链'">
      <form class="form-grid" @submit.prevent="submit">
        <div class="field">
          <label class="field__label" for="link-name">名称</label>
          <input id="link-name" v-model="form.name" class="input" type="text" maxlength="64" />
        </div>
        <div class="field">
          <label class="field__label" for="link-url">网址</label>
          <input id="link-url" v-model="form.url" class="input" type="url" placeholder="https://" />
        </div>
        <div class="field form-grid__full">
          <label class="field__label" for="link-avatar">头像地址</label>
          <input id="link-avatar" v-model="form.avatar" class="input" type="url" placeholder="可选" />
        </div>
        <div class="field form-grid__full">
          <label class="field__label" for="link-desc">简介</label>
          <input id="link-desc" v-model="form.description" class="input" type="text" maxlength="140" />
        </div>
        <div class="field">
          <label class="field__label" for="link-weight">排序权重</label>
          <input id="link-weight" v-model.number="form.sort_weight" class="input" type="number" />
        </div>
        <label class="check-row">
          <input v-model="form.is_visible" type="checkbox" />
          <span>在友链页显示</span>
        </label>
      </form>
      <template #footer>
        <button class="btn btn--ghost btn--sm" type="button" @click="editOpen = false">取消</button>
        <button class="btn btn--sm" type="button" :disabled="working" @click="submit">保存</button>
      </template>
    </AppModal>

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除友链"
      :message="`确定删除「${target?.name ?? ''}」吗？`"
      confirm-label="删除"
      :loading="working"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.link-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.link-avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  overflow: hidden;
  border-radius: 50%;
  background: var(--c-bg-alt);
  font-size: 12px;
  font-weight: 700;
  color: var(--c-ink-secondary);
}
.link-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.data-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
  align-self: end;
  height: 36px;
  font-size: 13px;
  color: var(--c-ink-secondary);
}
</style>
