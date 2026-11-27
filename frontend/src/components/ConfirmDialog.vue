<script setup lang="ts">
import AppModal from './AppModal.vue'
import AppButton from './AppButton.vue'

/** Confirmation dialog used by every destructive admin action. */
withDefaults(
  defineProps<{
    open: boolean
    title?: string
    message?: string
    confirmLabel?: string
    cancelLabel?: string
    danger?: boolean
    loading?: boolean
  }>(),
  {
    title: '确认操作',
    message: '该操作无法撤销，确定继续吗？',
    confirmLabel: '确认',
    cancelLabel: '取消',
    danger: true,
    loading: false,
  },
)

const emit = defineEmits<{ 'update:open': [value: boolean]; confirm: [] }>()
</script>

<template>
  <AppModal
    :open="open"
    :title="title"
    @update:open="emit('update:open', $event)"
  >
    <p class="t-callout c-secondary" style="line-height: 1.6">{{ message }}</p>
    <template #footer>
      <AppButton variant="quiet" size="sm" :disabled="loading" @click="emit('update:open', false)">
        {{ cancelLabel }}
      </AppButton>
      <AppButton
        :variant="danger ? 'danger' : 'primary'"
        size="sm"
        :loading="loading"
        @click="emit('confirm')"
      >
        {{ confirmLabel }}
      </AppButton>
    </template>
  </AppModal>
</template>
