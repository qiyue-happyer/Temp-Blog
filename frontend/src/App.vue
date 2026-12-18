<script setup lang="ts">
import { computed, watchEffect } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import { ConfigProvider } from 'reka-ui'

import AppToast from '@/components/AppToast.vue'
import CloudIcons from '@/components/CloudIcons.vue'
import ReadingProgress from '@/components/ReadingProgress.vue'
import SiteHeader from '@/components/SiteHeader.vue'
import { isReadingPath } from '@/utils/surface'

const route = useRoute()

/**
 * The header lives here rather than inside PageShell so it survives route
 * changes: the shell itself is mounted per view, and remounting the nav tore
 * down the active-tab pill mid-slide. Admin and login draw their own chrome.
 */
const showSiteHeader = computed(() => isReadingPath(route.path))

/**
 * `data-surface` scopes the Aurora layer (styles/aurora.css): the reading side
 * gets the new glass look, admin and login keep the neutral chrome they were
 * built with. It tracks the same condition as the header, so there is exactly
 * one definition of "reading page".
 */
watchEffect(() => {
  document.documentElement.dataset.surface = showSiteHeader.value ? 'reading' : 'admin'
})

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
    <CloudIcons />
    <ReadingProgress />
    <SiteHeader v-if="showSiteHeader" />
    <RouterView v-slot="{ Component, route: current }">
      <component :is="Component" :key="current.path" />
    </RouterView>
    <AppToast />
  </ConfigProvider>
</template>
