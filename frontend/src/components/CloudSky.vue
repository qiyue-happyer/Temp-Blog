<script setup lang="ts">
/**
 * 原型 K 的云景框景：顶/底部一整块天空与云层，全部由内联 SVG 绘制。
 * 渐变 stop 的颜色绑到 cloudscape.css 中的 --cs-* 变量，自动跟随明暗主题。
 * 每个实例的 defs id 用 useId 生成，避免多实例时 <defs> 冲突。
 */
import { useId } from 'vue'

withDefaults(defineProps<{ variant?: 'hero' | 'footer' }>(), { variant: 'hero' })

const uid = useId()
const blurA = `cs-blurA-${uid}`
const blurB = `cs-blurB-${uid}`
const sunGlow = `cs-sunGlow-${uid}`
const skyG = `cs-skyG-${uid}`
const ftG = `cs-ftG-${uid}`
const gradClass = `cs-grad-${uid.replace(/:/g, '')}`
</script>

<template>
  <!-- hero 视角 -->
  <svg
    v-if="variant === 'hero'"
    class="cs-sky-art"
    viewBox="0 0 1200 460"
    preserveAspectRatio="xMidYMid slice"
    aria-hidden="true"
  >
    <defs>
      <filter :id="blurA" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="16" />
      </filter>
      <filter :id="blurB" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="26" />
      </filter>
      <linearGradient :id="sunGlow" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fff8dc" stop-opacity=".95" />
        <stop offset="1" stop-color="#fff8dc" stop-opacity="0" />
      </linearGradient>
      <linearGradient :id="skyG" x1="0" y1="0" x2="0" y2="1" :class="gradClass">
        <stop class="g1" offset="0" />
        <stop class="g2" offset=".58" />
        <stop class="g3" offset="1" />
      </linearGradient>
    </defs>
    <rect width="1200" height="460" :fill="`url(#${skyG})`" />
    <circle cx="1206" cy="16" r="120" :fill="`url(#${sunGlow})`" opacity=".75" />
    <circle cx="1206" cy="16" r="64" fill="#fffbe8" opacity=".9" />
    <g :filter="`url(#${blurB})`" fill="#ffffff" opacity=".45">
      <ellipse cx="180" cy="120" rx="230" ry="76" />
      <ellipse cx="470" cy="70" rx="180" ry="58" />
      <ellipse cx="880" cy="150" rx="240" ry="70" />
    </g>
    <g :filter="`url(#${blurA})`" fill="#ffffff" opacity=".62">
      <ellipse cx="300" cy="210" rx="180" ry="54" />
      <ellipse cx="640" cy="180" rx="150" ry="46" />
      <ellipse cx="980" cy="250" rx="190" ry="58" />
    </g>
    <g :filter="`url(#${blurB})`" fill="#ffffff" opacity=".5">
      <ellipse cx="120" cy="330" rx="260" ry="70" />
      <ellipse cx="800" cy="360" rx="300" ry="80" />
    </g>
    <path d="M0 430c140-26 240 10 380 4s260-34 420-26 260 30 400 22v30H0Z" fill="#ffffff" opacity=".35" />
  </svg>

  <!-- footer 视角 -->
  <svg
    v-else
    class="cs-sky-art"
    viewBox="0 0 1200 320"
    preserveAspectRatio="xMidYMid slice"
    aria-hidden="true"
  >
    <defs>
      <filter :id="blurA" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="16" />
      </filter>
      <filter :id="blurB" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="26" />
      </filter>
      <linearGradient :id="ftG" x1="0" y1="0" x2="0" y2="1" :class="gradClass">
        <stop class="g1" offset="0" />
        <stop class="g2" offset="1" />
      </linearGradient>
    </defs>
    <rect width="1200" height="320" :fill="`url(#${ftG})`" />
    <g :filter="`url(#${blurB})`" fill="#ffffff" opacity=".5">
      <ellipse cx="260" cy="60" rx="240" ry="70" />
      <ellipse cx="900" cy="110" rx="280" ry="64" />
    </g>
    <g :filter="`url(#${blurA})`" fill="#ffffff" opacity=".6">
      <ellipse cx="580" cy="170" rx="300" ry="56" />
      <ellipse cx="1000" cy="240" rx="220" ry="54" />
    </g>
    <path d="M0 290c180-20 320 12 480 6s300-28 460-20 200 24 260 20v24H0Z" fill="#ffffff" opacity=".32" />
  </svg>
</template>

<style scoped>
.cs-sky-art {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
  pointer-events: none;
}
:global(.cs-grad) .g1,
:global([class*='cs-grad-']) .g1 {
  stop-color: var(--cs-sky);
}
:global([class*='cs-grad-']) .g2 {
  stop-color: var(--cs-cloud);
}
:global([class*='cs-grad-']) .g3 {
  stop-color: var(--cs-mist);
}
</style>
