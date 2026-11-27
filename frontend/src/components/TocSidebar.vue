<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import type { TocItem } from '@/api/types'

const props = defineProps<{ items: TocItem[] }>()

const activeId = ref('')
let observer: IntersectionObserver | null = null

/** Flatten h2 + h3 into a single reading order, like the server does. */
function flattened(): TocItem[] {
  const out: TocItem[] = []
  props.items.forEach((item) => {
    out.push(item)
    item.children?.forEach((child) => out.push(child))
  })
  return out
}

function select(id: string): void {
  activeId.value = id
  const element = document.getElementById(id)
  if (element) element.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function observe(): void {
  const nodes = flattened()
    .map((item) => document.getElementById(item.id))
    .filter((node): node is HTMLElement => Boolean(node))
  if (!nodes.length) return

  observer?.disconnect()
  observer = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
      if (visible[0]) activeId.value = visible[0].target.id
    },
    { rootMargin: '-72px 0px -70% 0px', threshold: 0 },
  )
  nodes.forEach((node) => observer?.observe(node))
}

onMounted(() => {
  nextTick(observe)
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <aside v-if="items.length" class="toc" aria-label="目录">
    <p class="toc__title">目录</p>
    <nav class="toc__list">
      <template v-for="item in items" :key="item.id">
        <a
          class="toc__link"
          :class="{ 'is-active': activeId === item.id }"
          :href="`#${item.id}`"
          @click.prevent="select(item.id)"
        >
          {{ item.text }}
        </a>
        <a
          v-for="child in item.children ?? []"
          :key="child.id"
          class="toc__link toc__link--h3"
          :class="{ 'is-active': activeId === child.id }"
          :href="`#${child.id}`"
          @click.prevent="select(child.id)"
        >
          {{ child.text }}
        </a>
      </template>
    </nav>
  </aside>
</template>
