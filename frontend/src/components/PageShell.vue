<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import CloudFooter from './CloudFooter.vue'
import { observeReveals } from '@/utils/dom'

/**
 * Reading-side shell: main slot, footer.  The sticky nav lives in `App.vue`
 * so it is not torn down and rebuilt on every route change (the active-tab
 * pill animates between tabs and needs to survive the switch).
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
    <CloudFooter v-if="!noFooter" />
  </div>
</template>

<style scoped>
.page-shell {
  display: flex;
  flex-direction: column;
  /* The 48px sticky nav is a sibling now, so the shell only has to fill the
     rest of the viewport — 100vh here would add a permanent scrollbar. */
  min-height: calc(100vh - 48px);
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
