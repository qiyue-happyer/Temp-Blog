<script setup lang="ts">
import { RouterView } from 'vue-router'
import { ConfigProvider } from 'reka-ui'

import AppToast from '@/components/AppToast.vue'

/**
 * Reka ships English copy for the labels it puts on assistive tech itself.
 * The site is Chinese-only, so the keys this site can actually reach are
 * translated here instead of leaking English names into a screen reader.
 */
const translations = {
  paginationLabel: '分页',
  paginationPrev: '上一页',
  paginationNext: '下一页',
  paginationFirst: '第一页',
  paginationLast: '最后一页',
  paginationPage: ({ page }: { page: number }) => `第 ${page} 页`,
  toastLabel: '通知',
  toastViewportLabel: '通知',
}
</script>

<template>
  <ConfigProvider :translations="translations">
    <RouterView v-slot="{ Component, route }">
      <component :is="Component" :key="route.path" />
    </RouterView>
    <AppToast />
  </ConfigProvider>
</template>
