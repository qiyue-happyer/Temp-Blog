<script setup lang="ts">
import { computed } from 'vue'

/**
 * 没有封面时使用的渐变占位符。
 *
 * 设计意图：文章卡片在没有封面时不会塌成一块空白，而是得到一张「安静的
 * 彩色纸」——低饱和对角渐变 + 三团柔光 + 一个几乎看不见的首字水印。颜色
 * 由 seed（通常是 slug）稳定派生，所以同一篇文章每次刷新、每次构建都是同
 * 一个颜色，翻页时也不会闪。
 *
 * 纯 CSS 实现：不产生请求、不占带宽、不会引起 CLS。
 */
const props = withDefaults(
  defineProps<{
    /** 稳定身份（建议用 slug）：决定配色与光斑位置。 */
    seed?: string
    /** 水印字（通常是标题首字）；留空则不渲染水印。 */
    glyph?: string
    /** 圆角档位，与所在容器一致。 */
    radius?: 'sm' | 'md' | 'lg'
    /** 宽高比，详情页横幅可以更扁。 */
    ratio?: string
  }>(),
  { seed: '', glyph: '', radius: 'sm', ratio: '16 / 9' },
)

/** 配色盘数量，与 tokens.css 里的 --cov-1..6 对应。 */
const PALETTES = 6
const BLOBS = 3

/** FNV-1a：短、分布均匀，且不需要任何依赖。 */
function hash(input: string): number {
  let h = 2166136261
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

/**
 * 收尾混淆（murmur3 的 finalizer）。
 *
 * 单纯用 FNV-1a 的低三位去取模很糟：短 slug 的低位几乎不变，相邻两篇
 * 文章常常撞到同一套色盘。过一遍 avalanche 混淆后，实测 demo 的三篇文
 * 章分别落在 3 / 1 / 5 号色盘，样本里六套色的分布也均匀。
 */
function mix(hashValue: number): number {
  let h = hashValue
  h ^= h >>> 16
  h = Math.imul(h, 0x7feb352d)
  h ^= h >>> 15
  h = Math.imul(h, 0x846ca68b)
  h ^= h >>> 16
  return h >>> 0
}

const seedHash = computed(() => hash(props.seed || props.glyph || 'cover'))

const palette = computed(() => (mix(seedHash.value) % PALETTES) + 1)

/** 三团柔光的位置、直径、透明度全部由 seed 派生。 */
const blobs = computed(() =>
  Array.from({ length: BLOBS }, (_, i) => {
    const h = hash(`${props.seed || props.glyph}-blob-${i}`)
    return {
      left: `${h % 100}%`,
      top: `${(h >>> 8) % 100}%`,
      size: `${46 + ((h >>> 16) % 46)}%`,
      opacity: 0.45 + ((h >>> 24) % 20) / 100,
    }
  }),
)

const initial = computed(() => {
  const source = props.glyph.trim()
  return source ? Array.from(source)[0].toUpperCase() : ''
})

const rootStyle = computed<Record<string, string>>(() => ({
  '--cov-a': `var(--cov-${palette.value}-a)`,
  '--cov-b': `var(--cov-${palette.value}-b)`,
  aspectRatio: props.ratio,
}))
</script>

<template>
  <div
    class="cover-ph"
    :class="`cover-ph--${radius}`"
    :style="rootStyle"
    aria-hidden="true"
    role="presentation"
  >
    <span
      v-for="(blob, i) in blobs"
      :key="i"
      class="cover-ph__blob"
      :style="{
        left: blob.left,
        top: blob.top,
        width: blob.size,
        height: blob.size,
        opacity: blob.opacity,
      }"
    />
    <span v-if="initial" class="cover-ph__glyph">{{ initial }}</span>
  </div>
</template>

<style scoped>
.cover-ph {
  position: relative;
  display: grid;
  place-items: center;
  width: 100%;
  overflow: hidden;
  isolation: isolate;
  background-image: linear-gradient(135deg, var(--cov-a), var(--cov-b));
  /* 让水印字号跟随容器宽度，卡片、侧栏、横幅都能自适应 */
  container-type: inline-size;
}

.cover-ph--sm {
  border-radius: var(--r-sm);
}

.cover-ph--md {
  border-radius: var(--r-md);
}

.cover-ph--lg {
  border-radius: var(--r-lg);
}

.cover-ph__blob {
  position: absolute;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 50%, var(--cov-blob), transparent 68%);
  filter: blur(16px);
  transform: translate(-50%, -50%);
  mix-blend-mode: soft-light;
  pointer-events: none;
}

.cover-ph__glyph {
  position: relative;
  z-index: 1;
  font-family: var(--font-display);
  font-size: 96px;
  font-size: 26cqw;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.04em;
  color: var(--cov-glyph);
  user-select: none;
  transform: translateY(-0.04em);
}
</style>
