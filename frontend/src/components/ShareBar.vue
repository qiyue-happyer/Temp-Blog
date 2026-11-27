<script setup lang="ts">
import { ref } from 'vue'

import { useToastStore } from '@/stores/toast'
import { copyText } from '@/utils/dom'

const props = defineProps<{ url: string; title: string }>()
const toast = useToastStore()
const copied = ref(false)

async function copyLink(): Promise<void> {
  const ok = await copyText(props.url)
  if (ok) {
    copied.value = true
    toast.success('链接已复制')
    window.setTimeout(() => (copied.value = false), 1600)
  } else {
    toast.error('复制失败，请手动复制地址栏')
  }
}

function shareTarget(kind: 'weibo' | 'x'): string {
  const text = encodeURIComponent(props.title)
  const link = encodeURIComponent(props.url)
  return kind === 'weibo'
    ? `https://service.weibo.com/share/share.php?url=${link}&title=${text}`
    : `https://twitter.com/intent/tweet?url=${link}&text=${text}`
}
</script>

<template>
  <div class="share-bar">
    <span class="t-caption c-tertiary">分享</span>
    <button class="share-bar__btn" type="button" @click="copyLink">
      {{ copied ? '已复制' : '复制链接' }}
    </button>
    <a class="share-bar__btn" :href="shareTarget('x')" target="_blank" rel="noopener noreferrer">
      分享到 X
    </a>
    <a class="share-bar__btn" :href="shareTarget('weibo')" target="_blank" rel="noopener noreferrer">
      分享到微博
    </a>
  </div>
</template>
