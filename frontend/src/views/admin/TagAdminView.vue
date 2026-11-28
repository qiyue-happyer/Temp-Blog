<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { tagsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { Tag } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import AppModal from '@/components/AppModal.vue'
import AppSelect from '@/components/AppSelect.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'

const toast = useToastStore()

const tags = ref<Tag[]>([])
const loading = ref(true)
const working = ref(false)

const editOpen = ref(false)
const editing = ref<Tag | null>(null)
const form = reactive({ name: '', slug: '' })

const mergeOpen = ref(false)
const mergeFrom = ref<number | null>(null)
const mergeTo = ref<number | null>(null)

const confirmOpen = ref(false)
const target = ref<Tag | null>(null)

const mergeCandidates = computed(() =>
  tags.value.filter((tag) => tag.id !== mergeFrom.value),
)

const mergeOptions = computed(() =>
  mergeCandidates.value.map((tag) => ({
    value: tag.id,
    label: `${tag.name}（${tag.post_count ?? 0}）`,
  })),
)

function onMergeTargetChange(value: string | number | null): void {
  mergeTo.value = typeof value === 'number' ? value : null
}

function openCreate(): void {
  editing.value = null
  form.name = ''
  form.slug = ''
  editOpen.value = true
}

function openEdit(tag: Tag): void {
  editing.value = tag
  form.name = tag.name
  form.slug = tag.slug
  editOpen.value = true
}

async function submit(): Promise<void> {
  if (!form.name.trim()) {
    toast.error('请填写标签名')
    return
  }
  working.value = true
  try {
    const payload = { name: form.name.trim(), slug: form.slug.trim() || null }
    if (editing.value) await tagsApi.update(editing.value.id, payload)
    else await tagsApi.create(payload)
    toast.success(editing.value ? '已更新' : '已创建')
    editOpen.value = false
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '保存失败'))
  } finally {
    working.value = false
  }
}

function askDelete(tag: Tag): void {
  target.value = tag
  confirmOpen.value = true
}

async function confirmDelete(): Promise<void> {
  if (!target.value) return
  working.value = true
  try {
    await tagsApi.remove(target.value.id)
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

function openMerge(from: Tag): void {
  mergeFrom.value = from.id
  mergeTo.value = null
  mergeOpen.value = true
}

async function submitMerge(): Promise<void> {
  if (!mergeFrom.value || !mergeTo.value) {
    toast.error('请选择要合并到的标签')
    return
  }
  working.value = true
  try {
    await tagsApi.merge(mergeFrom.value, mergeTo.value)
    toast.success('已合并')
    mergeOpen.value = false
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '合并失败'))
  } finally {
    working.value = false
  }
}

async function load(): Promise<void> {
  loading.value = true
  try {
    tags.value = await tagsApi.list()
  } catch (error) {
    toast.error(errorMessage(error, '标签加载失败'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('标签')
  void load()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">标签</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">共 {{ tags.length }} 个标签</p>
      </div>
      <button class="btn btn--sm" type="button" @click="openCreate">新建标签</button>
    </header>

    <AppSkeleton v-if="loading" :rows="5" />

    <EmptyState v-else-if="!tags.length" title="还没有标签" description="写文章时输入标签会自动创建，也可以在这里手动新建。" />

    <div v-else class="admin-panel">
      <table class="data-table">
        <thead>
          <tr>
            <th>名称</th>
            <th>Slug</th>
            <th style="width: 90px">文章数</th>
            <th style="width: 190px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="tag in tags" :key="tag.id">
            <td><span class="tag-pill">{{ tag.name }}</span></td>
            <td class="t-caption c-tertiary">/tags/{{ tag.slug }}</td>
            <td class="t-caption c-tertiary">{{ tag.post_count ?? 0 }}</td>
            <td>
              <div class="data-table__actions">
                <button class="link-btn" type="button" @click="openEdit(tag)">重命名</button>
                <button class="link-btn" type="button" @click="openMerge(tag)">合并</button>
                <button class="link-btn link-btn--danger" type="button" @click="askDelete(tag)">
                  删除
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppModal v-model:open="editOpen" :title="editing ? '重命名标签' : '新建标签'">
      <form class="stack-2" @submit.prevent="submit">
        <div class="field">
          <label class="field__label" for="tag-name">名称</label>
          <input id="tag-name" v-model="form.name" class="input" type="text" maxlength="64" />
        </div>
        <div class="field">
          <label class="field__label" for="tag-slug">Slug（留空自动生成）</label>
          <input id="tag-slug" v-model="form.slug" class="input" type="text" maxlength="64" />
        </div>
      </form>
      <template #footer>
        <button class="btn btn--ghost btn--sm" type="button" @click="editOpen = false">取消</button>
        <button class="btn btn--sm" type="button" :disabled="working" @click="submit">保存</button>
      </template>
    </AppModal>

    <AppModal v-model:open="mergeOpen" title="合并标签">
      <div class="stack-2">
        <p class="t-caption c-secondary">
          「{{ tags.find((tag) => tag.id === mergeFrom)?.name }}」下的文章会移到目标标签，原标签删除。
        </p>
        <div class="field">
          <span class="field__label">合并到</span>
          <AppSelect
            id="merge-target"
            label="合并到"
            :model-value="mergeTo"
            :options="mergeOptions"
            placeholder="选择一个标签"
            @update:model-value="onMergeTargetChange"
          />
        </div>
      </div>
      <template #footer>
        <button class="btn btn--ghost btn--sm" type="button" @click="mergeOpen = false">取消</button>
        <button class="btn btn--sm" type="button" :disabled="working" @click="submitMerge">合并</button>
      </template>
    </AppModal>

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="删除标签"
      :message="`确定删除「${target?.name ?? ''}」吗？文章不会被删除。`"
      confirm-label="删除"
      :loading="working"
      @confirm="confirmDelete"
    />
  </div>
</template>
