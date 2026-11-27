<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { postsApi } from '@/api'
import { errorMessage } from '@/api/http'
import type { PostListItem } from '@/api/types'
import AppSkeleton from '@/components/AppSkeleton.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { useToastStore } from '@/stores/toast'
import { applyDocumentTitle } from '@/utils/dom'
import { formatDateTime } from '@/utils/format'

const toast = useToastStore()

const posts = ref<PostListItem[]>([])
const loading = ref(true)
const page = ref(1)
const pages = ref(1)
const total = ref(0)
const confirmOpen = ref(false)
const target = ref<PostListItem | null>(null)
const working = ref(false)

async function load(): Promise<void> {
  loading.value = true
  try {
    const data = await postsApi.trash({ page: page.value, size: 20 })
    posts.value = data.items
    pages.value = data.meta.pages
    total.value = data.meta.total
  } catch (error) {
    toast.error(errorMessage(error, '回收站加载失败'))
  } finally {
    loading.value = false
  }
}

async function restore(post: PostListItem): Promise<void> {
  try {
    await postsApi.restore(post.id)
    toast.success('已恢复')
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '恢复失败'))
  }
}

function askPurge(post: PostListItem): void {
  target.value = post
  confirmOpen.value = true
}

async function purge(): Promise<void> {
  if (!target.value) return
  working.value = true
  try {
    await postsApi.remove(target.value.id, true)
    toast.success('已彻底删除')
    confirmOpen.value = false
    target.value = null
    await load()
  } catch (error) {
    toast.error(errorMessage(error, '删除失败'))
  } finally {
    working.value = false
  }
}

onMounted(() => {
  applyDocumentTitle('回收站')
  void load()
})
</script>

<template>
  <div class="admin-page">
    <header class="admin-page-head">
      <div>
        <h1 class="admin-page-title">回收站</h1>
        <p class="t-caption c-tertiary" style="margin-top: 4px">共 {{ total }} 篇，可恢复或彻底删除</p>
      </div>
      <RouterLink to="/admin/posts" class="btn btn--ghost btn--sm">返回文章</RouterLink>
    </header>

    <AppSkeleton v-if="loading" :rows="5" />

    <EmptyState v-else-if="!posts.length" title="回收站是空的" description="删除的文章会先放在这里。" />

    <div v-else class="admin-panel">
      <table class="data-table">
        <thead>
          <tr>
            <th>标题</th>
            <th style="width: 120px">删除时间</th>
            <th style="width: 130px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="post in posts" :key="post.id">
            <td>
              <div class="data-cell">
                <span class="data-table__title">{{ post.title }}</span>
                <span class="t-caption c-tertiary">/{{ post.slug }}</span>
              </div>
            </td>
            <td class="t-caption c-tertiary">{{ formatDateTime(post.updated_at) }}</td>
            <td>
              <div class="data-table__actions">
                <button class="link-btn" type="button" @click="restore(post)">恢复</button>
                <button class="link-btn link-btn--danger" type="button" @click="askPurge(post)">
                  彻底删除
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <Pagination
      v-if="pages > 1"
      :page="page"
      :pages="pages"
      :total="total"
      @update:page="(next: number) => { page = next; load() }"
    />

    <ConfirmDialog
      v-model:open="confirmOpen"
      title="彻底删除"
      :message="`「${target?.title ?? ''}」会被永久删除，无法恢复。`"
      confirm-label="彻底删除"
      :loading="working"
      @confirm="purge"
    />
  </div>
</template>

<style scoped>
.data-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
</style>
