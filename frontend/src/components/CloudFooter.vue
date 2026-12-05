<script setup lang="ts">
import { computed } from 'vue'

import CloudSky from './CloudSky.vue'
import { useSiteStore } from '@/stores/site'

const site = useSiteStore()
const year = new Date().getFullYear()
const copyright = computed(() => site.config.copyright || `© ${year} ${site.title}`)
</script>

<template>
  <footer class="cs-footer">
    <CloudSky variant="footer" />
    <div class="shell">
      <div class="cs-footer__inner">
        <h4>云的另一端，也有人在读</h4>
        <p>技术笔记、设计随想和偶尔的生活碎片。无广告、无追踪。</p>
        <div class="cs-footer__meta">
          <svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-cloud" /></svg>
          <span>{{ copyright }}</span>
          <i class="cs-dot" />
          <span>MADE WITH CARE</span>
          <i class="cs-dot" />
          <span>NO TRACKING</span>
        </div>
        <div class="cs-footer__links">
          <RouterLink v-for="link in site.navLinks" :key="link.to" :to="link.to">{{ link.label }}</RouterLink>
          <RouterLink to="/admin">管理</RouterLink>
        </div>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.cs-footer {
  position: relative;
  margin-top: 44px;
  padding: 58px 0 30px;
  overflow: hidden;
  text-align: center;
  background: var(--cs-mist);
  /*
   * 段落文字压在白云之上，通用 --cs-ink2 在深色下对比度只有约 1.7:1（几乎糊掉）。
   * 原型 K 的 footer 单独给了这行颜色（light #2c3a54 / dark #c3d0e2），移植时丢了，
   * 这里补回，并跟随同一个主题开关（data-theme 或系统偏好）。
   */
  --ft-p: #2c3a54;
}
html[data-theme='dark'] .cs-footer {
  --ft-p: #c3d0e2;
}
@media (prefers-color-scheme: dark) {
  html:not([data-theme]) .cs-footer {
    --ft-p: #c3d0e2;
  }
}
.cs-footer :deep(.cs-sky-art) {
  opacity: 0.9;
}
.cs-footer__inner {
  position: relative;
  z-index: 1;
}
.cs-footer h4 {
  font-size: 22px;
  margin: 0 0 10px;
  letter-spacing: -0.02em;
  color: var(--cs-ink);
}
.cs-footer p {
  font-size: 14px;
  color: var(--ft-p);
  margin: 0 0 18px;
}
.cs-footer__meta {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 22px;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.12em;
  color: var(--cs-ink2);
}
.cs-footer__links {
  display: flex;
  gap: 18px;
  justify-content: center;
  flex-wrap: wrap;
  margin-top: 12px;
  color: var(--cs-ink2);
  font-size: 13px;
}
.cs-footer__links a:hover {
  color: var(--cs-blurple);
}
</style>
