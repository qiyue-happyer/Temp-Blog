<script setup lang="ts">
import { computed } from 'vue'
import {
  PaginationEllipsis,
  PaginationList,
  PaginationListItem,
  PaginationNext,
  PaginationPrev,
  PaginationRoot,
} from 'reka-ui'

/** Thin wrapper over Reka's Pagination so call sites keep the old `page/pages/total` props. */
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

const current = computed<number>({
  get: () => props.page,
  set: (value) => emit('update:page', value),
})
</script>

<template>
  <PaginationRoot
    v-if="pages > 1"
    v-model:page="current"
    :total="pages"
    :items-per-page="1"
    :sibling-count="window"
    show-edges
    aria-label="分页"
    class="pagination"
  >
    <PaginationPrev class="pagination__btn" aria-label="上一页">‹</PaginationPrev>
    <PaginationList v-slot="{ items }" class="pagination__list">
      <template v-for="(item, index) in items" :key="index">
        <PaginationEllipsis
          v-if="item.type === 'ellipsis'"
          class="pagination__btn pagination__btn--gap"
        />
        <PaginationListItem
          v-else
          :value="item.value"
          class="pagination__btn"
          :class="{ 'is-active': item.value === page }"
        />
      </template>
    </PaginationList>
    <PaginationNext class="pagination__btn" aria-label="下一页">›</PaginationNext>
  </PaginationRoot>
</template>
