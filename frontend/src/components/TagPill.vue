<script setup lang="ts">
import { RouterLink } from 'vue-router'

withDefaults(defineProps<{ tag: { name: string; slug: string }; active?: boolean; count?: number }>(), {
  active: false,
  count: undefined,
})
</script>

<template>
  <RouterLink
    class="tag-pill"
    :class="{ 'is-active': active }"
    :to="`/tags/${tag.slug}`"
    :aria-current="active ? 'page' : undefined"
  >
    {{ tag.name }}
    <span v-if="count !== undefined" class="tag-pill__count">{{ count }}</span>
  </RouterLink>
</template>
