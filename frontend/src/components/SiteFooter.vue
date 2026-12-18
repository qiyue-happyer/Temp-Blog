<script setup lang="ts">
import { computed } from 'vue'

import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
const year = new Date().getFullYear()

const copyright = computed(() => site.config.copyright || `© ${year} ${site.title}`)
const description = computed(() => site.config.description || site.config.subtitle)
</script>

<template>
  <footer class="au-footer">
    <div class="shell shell--content">
      <div class="au-footer__inner">
        <div>
          <RouterLink to="/" class="au-footer__brand">
            <span class="au-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 2l1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9z" />
              </svg>
            </span>
            {{ site.title }}
          </RouterLink>
          <p v-if="description" class="au-footer__desc">{{ description }}</p>
        </div>
        <nav v-if="site.navLinks.length" class="au-footer__nav" aria-label="页脚导航">
          <RouterLink v-for="link in site.navLinks" :key="link.to" :to="link.to">
            {{ link.label }}
          </RouterLink>
        </nav>
      </div>

      <div class="au-footer__bottom">
        <span>
          {{ copyright }}
          <template v-if="site.config.footer_text"> · {{ site.config.footer_text }}</template>
        </span>
        <div class="au-footer__social">
          <a
            v-for="link in site.socialLinks"
            :key="link.url"
            :href="link.url"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ link.label }}
          </a>
          <a
            v-if="site.config.icp"
            href="https://beian.miit.gov.cn/"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ site.config.icp }}
          </a>
          <RouterLink to="/admin">管理</RouterLink>
        </div>
      </div>
    </div>
  </footer>
</template>
