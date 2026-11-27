<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/http'
import AppButton from '@/components/AppButton.vue'
import AppInput from '@/components/AppInput.vue'
import ThemeToggle from '@/components/ThemeToggle.vue'
import { useAuthStore } from '@/stores/auth'
import { useSiteStore } from '@/stores/site'
import { applyDocumentTitle } from '@/utils/dom'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const site = useSiteStore()

const username = ref('')
const password = ref('')
const error = ref('')
const submitting = ref(false)

const redirect = computed(() => {
  const raw = route.query.redirect
  const target = Array.isArray(raw) ? raw[0] : raw
  return typeof target === 'string' && target.startsWith('/') ? target : '/admin'
})

async function submit(): Promise<void> {
  if (!username.value.trim() || !password.value) {
    error.value = '请输入用户名和密码'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    await auth.login(username.value.trim(), password.value)
    await router.replace(redirect.value)
  } catch (loginError) {
    error.value = errorMessage(loginError, '登录失败，请检查用户名和密码')
  } finally {
    submitting.value = false
  }
}

onMounted(() => applyDocumentTitle('登录'))
</script>

<template>
  <main class="login-page">
    <div class="login-page__theme">
      <ThemeToggle />
    </div>
    <div class="login-card">
      <div class="stack stack-1" style="margin-bottom: var(--s-4)">
        <h1 class="login-card__title">{{ site.title }}</h1>
        <p class="login-card__sub c-secondary">
          {{ site.isPublicRead ? '登录后进入后台' : '站点尚未公开，请先登录' }}
        </p>
      </div>

      <form class="stack stack-3" novalidate @submit.prevent="submit">
        <AppInput
          v-model="username"
          label="用户名"
          autocomplete="username"
          placeholder="admin"
          required
        />
        <AppInput
          v-model="password"
          label="密码"
          type="password"
          autocomplete="current-password"
          placeholder="••••••••"
          required
        />
        <p v-if="error" class="field__error" role="alert">{{ error }}</p>
        <AppButton type="submit" block :loading="submitting">登录</AppButton>
      </form>

      <p class="t-caption c-tertiary" style="margin-top: var(--s-4); text-align: center">
        连续 5 次失败会锁定 15 分钟
      </p>
    </div>
    <RouterLink to="/" class="login-page__back t-caption">← 返回首页</RouterLink>
  </main>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: var(--s-4);
  position: relative;
}
.login-page__theme {
  position: absolute;
  top: var(--s-3);
  right: var(--s-3);
}
.login-page__back {
  position: absolute;
  bottom: var(--s-4);
  left: 50%;
  transform: translateX(-50%);
}
</style>
