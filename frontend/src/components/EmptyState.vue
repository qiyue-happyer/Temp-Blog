<script setup lang="ts">
import AppButton from './AppButton.vue'

withDefaults(
  defineProps<{
    title?: string
    description?: string
    actionLabel?: string
    actionTo?: string
  }>(),
  { title: '这里什么都没有', description: '' },
)
</script>

<template>
  <div class="empty-state">
    <slot name="icon" />
    <p class="empty-state__title">{{ title }}</p>
    <p v-if="description" class="t-caption c-tertiary">{{ description }}</p>
    <AppButton v-if="actionLabel" :to="actionTo" variant="ghost" size="sm">
      {{ actionLabel }}
    </AppButton>
    <slot />
  </div>
</template>
