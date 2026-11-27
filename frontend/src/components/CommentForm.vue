<script setup lang="ts">
import { reactive, ref } from 'vue'

import { commentsApi } from '@/api'
import { errorMessage } from '@/api/http'
import AppButton from './AppButton.vue'
import AppInput from './AppInput.vue'

const props = withDefaults(
  defineProps<{ postId: number; parentId?: number | null; replyToName?: string }>(),
  { parentId: null, replyToName: '' },
)

const emit = defineEmits<{ submitted: []; cancel: [] }>()

const form = reactive({ author_name: '', email: '', website: '', content: '' })
const errors = reactive<Record<string, string>>({})
const submitting = ref(false)

const STORAGE_KEY = 'purin.commenter'

function restoreIdentity(): void {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return
    const saved = JSON.parse(raw) as { author_name?: string; email?: string; website?: string }
    form.author_name = saved.author_name ?? ''
    form.email = saved.email ?? ''
    form.website = saved.website ?? ''
  } catch {
    /* ignore malformed storage */
  }
}

function rememberIdentity(): void {
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ author_name: form.author_name, email: form.email, website: form.website }),
    )
  } catch {
    /* ignore */
  }
}

restoreIdentity()

function validate(): boolean {
  Object.keys(errors).forEach((key) => delete errors[key])
  if (!form.author_name.trim()) errors.author_name = '请填写昵称'
  if (!form.content.trim()) errors.content = '评论内容不能为空'
  if (form.content.length > 4000) errors.content = '评论太长，请精简到 4000 字以内'
  if (form.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
    errors.email = '邮箱格式不正确'
  }
  return Object.keys(errors).length === 0
}

async function submit(): Promise<void> {
  if (!validate()) return
  submitting.value = true
  try {
    await commentsApi.create({
      post_id: props.postId,
      parent_id: props.parentId ?? null,
      author_name: form.author_name.trim(),
      email: form.email.trim() || null,
      website: form.website.trim() || null,
      content: form.content.trim(),
    })
    rememberIdentity()
    form.content = ''
    emit('submitted')
  } catch (error) {
    errors.content = errorMessage(error, '提交失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <form class="stack stack-3" novalidate @submit.prevent="submit">
    <p v-if="replyToName" class="t-caption c-secondary">
      回复 <strong>{{ replyToName }}</strong>
    </p>
    <div class="form-grid">
      <AppInput v-model="form.author_name" label="昵称" :error="errors.author_name" required :maxlength="80" />
      <AppInput v-model="form.email" label="邮箱（不公开）" type="email" :error="errors.email" :maxlength="255" />
      <div class="form-grid__span">
        <AppInput v-model="form.website" label="网站（选填）" placeholder="https://" :maxlength="500" />
      </div>
    </div>
    <AppInput
      v-model="form.content"
      label="评论"
      textarea
      :rows="4"
      :error="errors.content"
      :maxlength="4000"
      placeholder="友善发言，支持换行。"
    />
    <div class="row" style="gap: 10px">
      <AppButton type="submit" size="sm" :loading="submitting">提交评论</AppButton>
      <AppButton variant="quiet" size="sm" type="button" @click="emit('cancel')">取消</AppButton>
    </div>
  </form>
</template>
