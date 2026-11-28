<script setup lang="ts">
import {
  DialogClose,
  DialogContent,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from 'reka-ui'
import { computed, useSlots } from 'vue'

/**
 * Accessible modal built on Reka UI's Dialog primitive.
 *
 * Focus trap, ESC handling, body-scroll locking, outside-pointer guarding and
 * focus restore are handled by the library; this file only supplies the
 * Apple-style chrome and the app's `v-model:open` contract.
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    title?: string
    wide?: boolean
    closable?: boolean
  }>(),
  { title: '', wide: false, closable: true },
)

const emit = defineEmits<{ 'update:open': [value: boolean]; close: [] }>()

const slots = useSlots()
/** A visible header exists when there is a title or a custom head slot. */
const hasHead = computed(() => Boolean(props.title || slots.head))

/** Reka emits a plain boolean; keep `closable=false` from being bypassed. */
function onOpenChange(value: boolean): void {
  if (!value && !props.closable) return
  emit('update:open', value)
  if (!value) emit('close')
}
</script>

<template>
  <DialogRoot :open="open" @update:open="onOpenChange">
    <DialogPortal>
      <DialogOverlay class="modal-mask" />
      <DialogContent class="modal" :class="{ 'modal--wide': wide }">
        <header v-if="hasHead" class="modal__head">
          <DialogTitle class="modal__title">{{ title }}</DialogTitle>
          <slot name="head" />
          <DialogClose v-if="closable" class="btn btn--icon" aria-label="关闭">
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
            >
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </DialogClose>
        </header>
        <!-- Reka warns without a DialogTitle; keep one for screen readers. -->
        <DialogTitle v-else class="sr-only">{{ title || '对话框' }}</DialogTitle>
        <slot />
        <footer v-if="$slots.footer" class="modal__foot">
          <slot name="footer" />
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
