<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
import PageShell from '@/components/PageShell.vue'
</script>

<template>
  <PageShell width="narrow">
    <div style="padding: var(--s-8) 0">
      <EmptyState
        title="404 · 页面不存在"
        description="这个地址没有对应内容，也许链接已经失效。"
        action-label="回到首页"
        action-to="/"
      />
    </div>
  </PageShell>
</template>
