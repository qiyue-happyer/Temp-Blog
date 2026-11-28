<script setup lang="ts">
import { computed } from 'vue'

/**
 * 没有封面时使用的 SVG 占位符。
 *
 * 设计意图：文章卡片在没有封面时不会塌成一块空白，而是得到一张「安静的
 * 版画」——低饱和渐变底 + 一组由 seed 派生的几何图形（大圆 / 环 / 三角 /
 * 波浪线），像一本书的装帧封面。颜色与图形形状由 seed（通常是 slug）稳定
 * 派生，所以同一篇文章每次刷新、每次构建都是同一个图案，翻页时也不会闪。
 *
 * 内联 SVG 实现：不产生请求、不占带宽、不会引起 CLS，且图形在任何缩放下
 * 边缘都是锐利的（渐变模糊光斑做不到）。
 */
const props = withDefaults(
  defineProps<{
    /** 稳定身份（建议用 slug）：决定配色与图案形状。 */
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
/** 图案形状数量：0 大圆、1 同心环、2 三角、3 波浪、4 半圆、5 斜纹。 */
const SHAPES = 6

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

/** 主图案形状：由 seed 派生，六选一。 */
const shape = computed(() => mix(hash(`${props.seed}-shape`)) % SHAPES)

/** 图案主圆心的位置与直径，全部由 seed 派生（viewBox 800×450 坐标系）。 */
const motif = computed(() => {
  const h = hash(`${props.seed}-motif`)
  return {
    cx: 220 + ((h >>> 4) % 360),
    cy: 110 + ((h >>> 14) % 230),
    r: 120 + ((h >>> 24) % 110),
    rotate: -12 + ((h >>> 8) % 25),
  }
})

/** 次级图形：一小一大的两个空心轮廓，跟主图案错开。 */
const accents = computed(() => {
  const a = hash(`${props.seed}-acc-a`)
  const b = hash(`${props.seed}-acc-b`)
  return [
    { cx: 60 + ((a >>> 4) % 160), cy: 60 + ((a >>> 14) % 330), r: 26 + ((a >>> 24) % 30) },
    { cx: 560 + ((b >>> 4) % 200), cy: 60 + ((b >>> 14) % 330), r: 40 + ((b >>> 24) % 44) },
  ]
})

/** 波浪路径（shape=3 时使用），由 seed 控制相位。 */
const wavePath = computed(() => {
  const h = hash(`${props.seed}-wave`)
  const amp = 26 + ((h >>> 6) % 20)
  const mid = 300 + ((h >>> 16) % 90)
  return `M0 ${mid + amp} C 100 ${mid - amp}, 200 ${mid + amp * 1.6}, 330 ${mid} S 560 ${mid - amp}, 660 ${mid + amp * 0.8} S 760 ${mid - amp * 1.2}, 800 ${mid}`
})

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
    <svg
      class="cover-ph__art"
      viewBox="0 0 800 450"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient :id="`covg-${seedHash}`" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" class="cover-ph__stop-a" />
          <stop offset="1" class="cover-ph__stop-b" />
        </linearGradient>
        <clipPath :id="`covclip-${seedHash}`">
          <rect width="800" height="450" />
        </clipPath>
      </defs>
      <g :clip-path="`url(#covclip-${seedHash})`">
        <rect width="800" height="450" :fill="`url(#covg-${seedHash})`" />

        <!-- 次级轮廓：细线空心圈，永远在主图案后面 -->
        <circle
          v-for="(a, i) in accents"
          :key="i"
          :cx="a.cx"
          :cy="a.cy"
          :r="a.r"
          class="cover-ph__ring"
          fill="none"
          stroke="var(--cov-line)"
          :stroke-width="i === 0 ? 1.5 : 2.5"
        />

        <!-- 主图案：六种形状按 seed 选择 -->
        <g v-if="shape === 0" class="cover-ph__motif">
          <circle :cx="motif.cx" :cy="motif.cy" :r="motif.r" fill="var(--cov-shape)" />
        </g>
        <g v-else-if="shape === 1" class="cover-ph__motif">
          <circle :cx="motif.cx" :cy="motif.cy" :r="motif.r" fill="none" stroke="var(--cov-shape)" stroke-width="14" />
          <circle :cx="motif.cx" :cy="motif.cy" :r="motif.r * 0.62" fill="none" stroke="var(--cov-shape)" stroke-width="7" opacity="0.55" />
        </g>
        <g v-else-if="shape === 2" class="cover-ph__motif" :transform="`rotate(${motif.rotate} ${motif.cx} ${motif.cy})`">
          <path
            :d="`M ${motif.cx} ${motif.cy - motif.r} L ${motif.cx + motif.r} ${motif.cy + motif.r * 0.8} L ${motif.cx - motif.r} ${motif.cy + motif.r * 0.8} Z`"
            fill="var(--cov-shape)"
          />
        </g>
        <g v-else-if="shape === 3" class="cover-ph__motif">
          <path :d="wavePath" fill="none" stroke="var(--cov-shape)" stroke-width="12" stroke-linecap="round" />
        </g>
        <g v-else-if="shape === 4" class="cover-ph__motif">
          <path
            :d="`M ${motif.cx - motif.r} ${motif.cy} A ${motif.r} ${motif.r} 0 0 1 ${motif.cx + motif.r} ${motif.cy} Z`"
            fill="var(--cov-shape)"
          />
        </g>
        <g v-else class="cover-ph__motif" :transform="`rotate(${motif.rotate} ${motif.cx} ${motif.cy})`">
          <rect :x="motif.cx - motif.r" :y="motif.cy - 9" :width="motif.r * 2" height="18" rx="9" fill="var(--cov-shape)" />
          <rect :x="motif.cx - motif.r" :y="motif.cy + 22" :width="motif.r * 1.4" height="18" rx="9" fill="var(--cov-shape)" opacity="0.55" />
        </g>
      </g>
    </svg>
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

.cover-ph__art {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}

.cover-ph__stop-a {
  stop-color: var(--cov-a);
}

.cover-ph__stop-b {
  stop-color: var(--cov-b);
}

.cover-ph__ring {
  opacity: 0.5;
}

.cover-ph__motif {
  opacity: 0.9;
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
