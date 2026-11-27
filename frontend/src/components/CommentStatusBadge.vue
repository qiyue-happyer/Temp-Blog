<script setup lang="ts">
import { computed } from 'vue'

import type { CommentStatus, PostStatus } from '@/api/types'
import { commentStatusLabel, statusLabel } from '@/utils/format'

const props = defineProps<{ status: CommentStatus | PostStatus }>()

const text = computed(() =>
  props.status === 'pending' || props.status === 'approved' || props.status === 'spam'
    ? commentStatusLabel(props.status)
    : statusLabel(props.status),
)
</script>

<template>
  <span class="badge" :class="`badge--${status}`">{{ text }}</span>
</template>
