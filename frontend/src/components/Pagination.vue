<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    page: number
    pages: number
    total?: number
    window?: number
  }>(),
  { total: 0, window: 2 },
)

const emit = defineEmits<{ 'update:page': [value: number] }>()

/** Compact page list: first, last, and a window around the current page. */
const items = computed<(number | 'gap')[]>(() => {
  const total = Math.max(1, props.pages)
  const current = Math.min(Math.max(1, props.page), total)
  const span = props.window
  const list: (number | 'gap')[] = []
  const start = Math.max(2, current - span)
  const end = Math.min(total - 1, current + span)

  list.push(1)
  if (start > 2) list.push('gap')
  for (let index = start; index <= end; index += 1) list.push(index)
  if (end < total - 1) list.push('gap')
  if (total > 1) list.push(total)
  return list
})

function go(target: number): void {
  if (target < 1 || target > props.pages || target === props.page) return
  emit('update:page', target)
}
</script>

<template>
  <nav v-if="pages > 1" class="pagination" aria-label="分页">
    <button class="pagination__btn" :disabled="page <= 1" aria-label="上一页" @click="go(page - 1)">
      ‹
    </button>
    <template v-for="(item, index) in items" :key="`${item}-${index}`">
      <span v-if="item === 'gap'" class="pagination__btn" aria-hidden="true">…</span>
      <button
        v-else
        class="pagination__btn"
        :class="{ 'is-active': item === page }"
        :aria-current="item === page ? 'page' : undefined"
        @click="go(item)"
      >
        {{ item }}
      </button>
    </template>
    <button
      class="pagination__btn"
      :disabled="page >= pages"
      aria-label="下一页"
      @click="go(page + 1)"
    >
      ›
    </button>
  </nav>
</template>
