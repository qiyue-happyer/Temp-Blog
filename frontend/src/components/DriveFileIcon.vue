<script setup lang="ts">
import { computed } from 'vue'

/**
 * 文件类型标记：色块 + 扩展名，不依赖任何图标库。
 * 分类只影响色相，尺寸由 --sz 控制，所以同一套样式能同时用在表格行（小）
 * 与公开页卡片（大）里。
 */
const props = withDefaults(
  defineProps<{
    ext?: string
    mime?: string
    size?: number
    /**
     * 铺满父容器（公开资源卡片用）。
     * 表格行里那个 36px 的小方块需要一个固定尺寸，卡片封面位却希望
     * 色块撑满 16:9 的整块版面——用同一个组件、两种排法，省掉一份
     * 重复的类型配色表。
     */
    fill?: boolean
  }>(),
  { ext: '', mime: '', size: 36, fill: false },
)

const CATEGORY: Record<string, string> = {
  // 文档
  pdf: 'doc', doc: 'doc', docx: 'doc', txt: 'doc', md: 'doc', rtf: 'doc',
  xls: 'sheet', xlsx: 'sheet', csv: 'sheet',
  ppt: 'slide', pptx: 'slide', key: 'slide',
  // 影像
  png: 'image', jpg: 'image', jpeg: 'image', gif: 'image', webp: 'image',
  svg: 'image', bmp: 'image', avif: 'image', heic: 'image',
  // 音视频
  mp4: 'video', mov: 'video', mkv: 'video', webm: 'video', avi: 'video',
  mp3: 'audio', wav: 'audio', flac: 'audio', m4a: 'audio', ogg: 'audio',
  // 压缩包
  zip: 'archive', rar: 'archive', '7z': 'archive', tar: 'archive', gz: 'archive', bz2: 'archive',
  // 代码 / 数据
  js: 'code', ts: 'code', py: 'code', json: 'code', html: 'code', css: 'code',
  java: 'code', go: 'code', rs: 'code', sh: 'code', ps1: 'code', yml: 'code', yaml: 'code',
  // 安装包
  exe: 'install', msi: 'install', dmg: 'install', apk: 'install', deb: 'install', appimage: 'install',
}

const cleanExt = computed(() => (props.ext || '').toLowerCase().replace(/^\./, ''))
const category = computed(() => CATEGORY[cleanExt.value] ?? 'other')
const label = computed(() => (cleanExt.value ? cleanExt.value.slice(0, 4) : 'FILE'))
</script>

<template>
  <span
    class="dfi"
    :class="[`dfi--${category}`, { 'dfi--fill': fill }]"
    :style="fill ? undefined : { '--sz': `${size}px` }"
    aria-hidden="true"
  >
    <span class="dfi__label">{{ label }}</span>
  </span>
</template>

<style scoped>
.dfi {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: var(--sz);
  height: var(--sz);
  border-radius: calc(var(--sz) * 0.26);
  background: var(--c-bg-alt);
  color: var(--c-ink-secondary);
}

.dfi__label {
  font-family: var(--font-mono);
  /* 跟随方块尺寸缩放，同一组件放到 28px 或 56px 都合适 */
  font-size: calc(var(--sz) * 0.3);
  font-weight: 700;
  letter-spacing: 0.02em;
  line-height: 1;
  text-transform: uppercase;
}

/* 铺满模式：卡片封面位不再是「一大块空白 + 一个小方块」，
   整块版面都染成该类型的颜色，扩展名跟着容器宽度放大。 */
.dfi--fill {
  width: 100%;
  height: 100%;
  border-radius: 0;
  container-type: inline-size;
}

.dfi--fill .dfi__label {
  font-size: clamp(20px, 13cqw, 40px);
  letter-spacing: 0.04em;
}

.dfi--doc {
  background: var(--c-accent-tint);
  color: var(--c-accent);
}
.dfi--sheet {
  background: var(--c-success-tint);
  color: var(--c-success);
}
.dfi--slide {
  background: var(--c-warning-tint);
  color: var(--c-warning);
}
.dfi--image {
  background: var(--c-accent-tint);
  color: var(--c-accent);
}
.dfi--video {
  background: var(--c-danger-tint);
  color: var(--c-danger);
}
.dfi--audio {
  background: var(--c-warning-tint);
  color: var(--c-warning);
}
.dfi--archive {
  background: var(--c-warning-tint);
  color: var(--c-warning);
}
.dfi--code {
  background: var(--c-success-tint);
  color: var(--c-success);
}
.dfi--install {
  background: var(--c-bg-alt);
  color: var(--c-ink-secondary);
}
.dfi--other {
  background: var(--c-bg-alt);
  color: var(--c-ink-secondary);
}
</style>
