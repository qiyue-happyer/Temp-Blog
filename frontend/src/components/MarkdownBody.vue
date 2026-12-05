<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'

/** Renders server-produced, sanitized HTML with a click-to-zoom lightbox. */
const props = defineProps<{ html: string }>()

const root = ref<HTMLElement | null>(null)
const lightboxSrc = ref<string | null>(null)
const copiedIndex = ref<number | null>(null)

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

/** Wrap every <pre> in a cloudscape code shell with a copy button. */
function decorateCodeBlocks(): void {
  if (!root.value) return
  root.value.querySelectorAll<HTMLPreElement>('pre').forEach((pre, index) => {
    if (pre.parentElement?.classList.contains('cs-code')) return
    const shell = document.createElement('div')
    shell.className = 'cs-code'
    const bar = document.createElement('div')
    bar.className = 'cs-code__bar'
    const name = document.createElement('span')
    name.className = 'cs-code__name'
    name.innerHTML =
      '<svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-copy" /></svg><span>代码</span>'
    const copy = document.createElement('button')
    copy.type = 'button'
    copy.className = 'cs-code__copy'
    copy.setAttribute('aria-label', '复制代码')
    copy.innerHTML =
      '<svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-copy" /></svg><span>复制</span>'
    copy.addEventListener('click', () => void copyCode(pre, copy, index))
    bar.append(name, copy)
    pre.parentNode?.insertBefore(shell, pre)
    shell.append(bar, pre)
  })
}

async function copyCode(pre: HTMLPreElement, button: HTMLButtonElement, index: number): Promise<void> {
  const text = pre.innerText
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const area = document.createElement('textarea')
    area.value = text
    document.body.appendChild(area)
    area.select()
    document.execCommand('copy')
    area.remove()
  }
  copiedIndex.value = index
  button.innerHTML =
    '<svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-check" /></svg><span>已复制</span>'
  window.setTimeout(() => {
    copiedIndex.value = null
    button.innerHTML =
      '<svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-copy" /></svg><span>复制</span>'
  }, 1800)
}

onMounted(() => {
  root.value?.addEventListener('click', openLightbox)
  decorateCodeBlocks()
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
