<script setup lang="ts">
import { computed } from 'vue'

import { useThemeStore } from '@/stores/theme'

const theme = useThemeStore()
const label = computed(() =>
  theme.mode === 'auto' ? '跟随系统' : theme.isDark ? '深色' : '浅色',
)
</script>

<template>
  <button
    class="btn btn--icon"
    type="button"
    :aria-label="`切换主题（当前：${label}）`"
    :title="label"
    @click="theme.toggle()"
  >
    <svg
      v-if="theme.isDark"
      width="17"
      height="17"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.7"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="4.2" />
      <path d="M12 2.8v2.2M12 19v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.8 12H5M19 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" />
    </svg>
    <svg
      v-else
      width="17"
      height="17"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.7"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M20.4 14.6A8.6 8.6 0 019.4 3.6a8.8 8.8 0 1011 11z" />
    </svg>
  </button>
</template>
