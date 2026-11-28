<script setup lang="ts">
import { ToastProvider, ToastRoot, ToastViewport } from 'reka-ui'

import { useToastStore } from '@/stores/toast'

/**
 * Toast host built on Reka UI. The library owns the timers, hover/focus pause,
 * escape handling, swipe-to-close and the polite live region; this file maps
 * the store's items onto `ToastRoot` and keeps the Apple styling.
 */
const toast = useToastStore()

/**
 * Reka reports the close first and unmounts after its exit animation, but our
 * list is store-driven: dropping the item immediately would kill the animation.
 * Hold it for the 180ms `toast-out` duration, then remove it.
 */
const EXIT_MS = 180

function onOpenChange(id: number, open: boolean): void {
  if (open) return
  window.setTimeout(() => toast.dismiss(id), EXIT_MS)
}
</script>

<template>
  <ToastProvider :duration="3200" label="通知">
    <ToastViewport class="toast-host" label="通知">
      <ToastRoot
        v-for="item in toast.items"
        :key="item.id"
        :open="true"
        :duration="item.duration"
        :class="['toast', `toast--${item.kind}`]"
        @update:open="(open: boolean) => onOpenChange(item.id, open)"
      >
        {{ item.message }}
      </ToastRoot>
    </ToastViewport>
  </ToastProvider>
</template>
