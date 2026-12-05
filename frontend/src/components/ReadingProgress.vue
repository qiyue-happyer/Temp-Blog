<script setup lang="ts">
/** 顶部阅读进度条：跟随正文滚动，进度 = 滚动距离 / 可滚动高度。 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

const width = ref(0)
let raf = 0

function update(): void {
  const doc = document.documentElement
  const scrollable = doc.scrollHeight - window.innerHeight
  const ratio = scrollable > 0 ? window.scrollY / scrollable : 0
  width.value = Math.min(100, Math.max(0, ratio * 100))
}

function onScroll(): void {
  if (raf) return
  raf = window.requestAnimationFrame(() => {
    raf = 0
    update()
  })
}

onMounted(() => {
  update()
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', onScroll)
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', onScroll)
  if (raf) window.cancelAnimationFrame(raf)
})
</script>

<template>
  <div class="reading-progress" :style="{ width: `${width}%` }" role="presentation" />
</template>
