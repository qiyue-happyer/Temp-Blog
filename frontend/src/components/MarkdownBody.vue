<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'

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

onMounted(() => {
  root.value?.addEventListener('click', openLightbox)
})

onBeforeUnmount(() => {
  root.value?.removeEventListener('click', openLightbox)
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
  <DialogRoot :open="Boolean(lightboxSrc)" @update:open="(open: boolean) => !open && closeLightbox()">
    <DialogPortal>
      <DialogOverlay class="lightbox-mask" />
      <DialogContent class="lightbox" @click="closeLightbox">
        <DialogTitle class="sr-only">图片预览</DialogTitle>
        <img :src="lightboxSrc ?? ''" alt="" />
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
