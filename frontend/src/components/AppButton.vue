<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

/**
 * One button for links and actions.  ``to`` renders a RouterLink, ``href`` an
 * anchor, otherwise a real <button>.  Visual variants come from components.css.
 */
const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'ghost' | 'quiet' | 'danger'
    size?: 'md' | 'sm' | 'xs'
    to?: string
    href?: string
    type?: 'button' | 'submit' | 'reset'
    disabled?: boolean
    block?: boolean
    loading?: boolean
  }>(),
  { variant: 'primary', size: 'md', type: 'button', disabled: false, block: false, loading: false },
)

const classes = computed(() => [
  'btn',
  props.variant !== 'primary' ? `btn--${props.variant}` : '',
  props.size !== 'md' ? `btn--${props.size}` : '',
  props.block ? 'btn--block' : '',
])

const isDisabled = computed(() => props.disabled || props.loading)
</script>

<template>
  <RouterLink v-if="to" :to="to" :class="classes">
    <slot />
  </RouterLink>
  <a v-else-if="href" :href="href" :class="classes" target="_blank" rel="noopener noreferrer">
    <slot />
  </a>
  <button v-else :type="type" :class="classes" :disabled="isDisabled" :aria-busy="loading">
    <slot />
  </button>
</template>
