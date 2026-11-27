<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import SiteFooter from './SiteFooter.vue'
import SiteHeader from './SiteHeader.vue'
import { observeReveals } from '@/utils/dom'

/**
 * Reading-side shell: sticky nav, main slot, footer.
 * ``bleed`` skips the centred column so the view can lay out full-width
 * sections (the home page hero) and wrap its own `.shell`s.
 */
withDefaults(
  defineProps<{ width?: 'narrow' | 'content' | 'wide'; noFooter?: boolean; bleed?: boolean }>(),
  { width: 'content', noFooter: false, bleed: false },
)

const route = useRoute()
const main = ref<HTMLElement | null>(null)
let cleanup = () => undefined as void
let mutations: MutationObserver | null = null
let scheduled = 0

function refreshReveals(): void {
  cleanup()
  cleanup = observeReveals(main.value ?? document)
}

/**
 * Views fill their lists asynchronously, so `.reveal` nodes keep appearing
 * after mount. Re-scan (rAF-throttled) whenever the subtree changes, otherwise
 * late-rendered cards stay stuck at opacity 0.
 */
function scheduleRefresh(): void {
  if (scheduled) return
  scheduled = window.requestAnimationFrame(() => {
    scheduled = 0
    refreshReveals()
  })
}

watch(() => route.fullPath, scheduleRefresh)

onMounted(() => {
  refreshReveals()
  if ('MutationObserver' in window) {
    mutations = new MutationObserver(scheduleRefresh)
    mutations.observe(main.value ?? document.body, { childList: true, subtree: true })
  }
})

onBeforeUnmount(() => {
  cleanup()
  mutations?.disconnect()
  mutations = null
  if (scheduled) window.cancelAnimationFrame(scheduled)
})
</script>

<template>
  <div class="page-shell">
    <a class="sr-only" href="#main">跳到主要内容</a>
    <SiteHeader />
    <main id="main" ref="main" class="page-main" :class="{ 'page-main--bleed': bleed }">
      <div v-if="bleed">
        <slot />
      </div>
      <div
        v-else
        class="shell"
        :class="{
          'shell--narrow': width === 'narrow',
          'shell--wide': width === 'wide',
        }"
      >
        <slot />
      </div>
    </main>
    <SiteFooter v-if="!noFooter" />
  </div>
</template>

<style scoped>
.page-shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.page-main {
  flex: 1;
  padding-top: var(--s-5);
}
/**
 * Bleed views own their own top edge (the home hero paints a blurred radial
 * wash). Keeping the 48px shell gap there left a band of plain background
 * above the gradient, which read as a hard seam under the translucent nav.
 */
.page-main--bleed {
  padding-top: 0;
}
</style>
