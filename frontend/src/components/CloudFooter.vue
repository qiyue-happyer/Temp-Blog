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
   * 这一整块文字都压在白云上，用通用正文色会糊掉：
   * 深色模式下 --cs-ink2 与云层亮度几乎相同，实测对比度只有 1.5~1.9:1。
   * 因此 footer 自带一套文字色与云层透明度（暗色下把云压淡到 0.55），
   * 保证最差的云区也能达到 3:1 以上；跟随 data-theme 或系统偏好两种主题来源。
   */
  --ft-h4: var(--cs-ink);
  --ft-p: #2c3a54;
  --ft-meta: #5b6079;
  --ft-link: #0b4f9e;
  --ft-art: 0.9;
}
html[data-theme='dark'] .cs-footer {
  --ft-h4: #eef3fb;
  --ft-p: #dbe6f5;
  --ft-meta: #a9bcd6;
  --ft-link: #9dc4ff;
  --ft-art: 0.55;
}
@media (prefers-color-scheme: dark) {
  html:not([data-theme]) .cs-footer {
    --ft-h4: #eef3fb;
    --ft-p: #dbe6f5;
    --ft-meta: #a9bcd6;
    --ft-link: #9dc4ff;
    --ft-art: 0.55;
  }
}
.cs-footer :deep(.cs-sky-art) {
  opacity: var(--ft-art);
}
.cs-footer__inner {
  position: relative;
  z-index: 1;
}
.cs-footer h4 {
  font-size: 22px;
  margin: 0 0 10px;
  letter-spacing: -0.02em;
  color: var(--ft-h4);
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
  color: var(--ft-meta);
}
.cs-footer__links {
  display: flex;
  gap: 18px;
  justify-content: center;
  flex-wrap: wrap;
  margin-top: 12px;
  color: var(--ft-meta);
  font-size: 13px;
}
.cs-footer__links a {
  color: var(--ft-link);
}
.cs-footer__links a:hover {
  color: var(--cs-blurple);
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
