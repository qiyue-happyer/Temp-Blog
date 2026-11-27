<script setup lang="ts">
import { computed } from 'vue'

import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
const year = new Date().getFullYear()

const copyright = computed(() => {
  if (site.config.copyright) return site.config.copyright
  return `© ${year} ${site.title}`
})
</script>

<template>
  <footer class="site-footer">
    <div class="shell">
      <div class="site-footer__inner">
        <div class="stack" style="gap: 4px">
          <span>{{ copyright }}</span>
          <span v-if="site.config.footer_text">{{ site.config.footer_text }}</span>
        </div>
        <div class="row wrap" style="gap: var(--s-2)">
          <a v-for="link in site.socialLinks" :key="link.url" :href="link.url" target="_blank" rel="noopener noreferrer">
            {{ link.label }}
          </a>
          <a v-if="site.config.icp" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">
            {{ site.config.icp }}
          </a>
          <RouterLink to="/admin">管理</RouterLink>
        </div>
      </div>
    </div>
  </footer>
</template>
