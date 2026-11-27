<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/** Renders server-produced, sanitized HTML with a click-to-zoom lightbox. */
const props = defineProps<{ html: string }>()

const root = ref<HTMLElement | null>(null)
const lightboxSrc = ref<string | null>(null)

function openLightbox(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (target?.tagName !== 'IMG') return
  const src = target.getAttribute('src')
  if (!src) return
  lightboxSrc.value = src
}

function closeLightbox(): void {
  lightboxSrc.value = null
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') closeLightbox()
}

watch(lightboxSrc, (value) => {
  if (value) document.addEventListener('keydown', onKeydown)
  else document.removeEventListener('keydown', onKeydown)
})

onMounted(() => {
  root.value?.addEventListener('click', openLightbox)
})

onBeforeUnmount(() => {
  root.value?.removeEventListener('click', openLightbox)
  document.removeEventListener('keydown', onKeydown)
})

/** Scroll to an anchor produced by the server-side TOC. */
async function scrollToAnchor(id: string): Promise<void> {
  await nextTick()
  const element = document.getElementById(id)
  if (element) {
    element.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

defineExpose({ scrollToAnchor })
</script>

<template>
  <div ref="root" class="markdown-body" v-html="props.html" />
  <Teleport to="body">
    <div v-if="lightboxSrc" class="lightbox" @click="closeLightbox">
      <img :src="lightboxSrc" alt="" />
    </div>
  </Teleport>
</template>
