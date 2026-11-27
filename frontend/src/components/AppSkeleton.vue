<script setup lang="ts">
withDefaults(defineProps<{ rows?: number; height?: string }>(), { rows: 3, height: '' })
</script>

<template>
  <div class="stack stack-2" aria-hidden="true">
    <div
      v-for="index in rows"
      :key="index"
      class="skeleton"
      :style="{ height: height || '18px', width: index === rows ? '62%' : '100%' }"
    />
  </div>
</template>
