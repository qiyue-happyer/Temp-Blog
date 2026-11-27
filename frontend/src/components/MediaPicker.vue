<script setup lang="ts">
import ImageUploader from './ImageUploader.vue'

/**
 * Thin wrapper used by the editor/post form: opens the media library in
 * "pick one" mode and hands the chosen URL back to the caller.
 */
defineProps<{ open: boolean; multiple?: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean]; picked: [url: string] }>()
</script>

<template>
  <ImageUploader
    :open="open"
    :multiple="multiple"
    return-mode
    @update:open="emit('update:open', $event)"
    @picked="emit('picked', $event)"
  />
</template>
