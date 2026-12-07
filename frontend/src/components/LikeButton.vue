<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { postsApi } from '@/api'
import { useToastStore } from '@/stores/toast'

/**
 * 文章页的「喜欢」按钮。
 *
 * 计数来自 `posts.like_count`（`post_likes` 明细表的物化值），同一访客按 IP
 * 哈希只能投一次，再点即取消——所以按钮是有状态的，不是一次性的鼓掌。
 */
const props = defineProps<{ slug: string; likeCount: number }>()

const toast = useToastStore()
const liked = ref(false)
const count = ref(props.likeCount)
const pending = ref(false)
const ready = ref(false)

watch(
  () => [props.slug, props.likeCount] as const,
  async ([slug, initial]) => {
    count.value = initial
    liked.value = false
    ready.value = false
    if (!slug) return
    try {
      const state = await postsApi.likeState(slug)
      liked.value = state.liked
      count.value = state.like_count
    } catch {
      // 站点私有 / 未登录时静默降级成「未喜欢」。
    } finally {
      ready.value = true
    }
  },
  { immediate: true },
)

const label = computed(() => (liked.value ? '已喜欢' : '喜欢'))

async function toggle(): Promise<void> {
  if (pending.value || !props.slug) return
  pending.value = true
  const before = { liked: liked.value, count: count.value }
  liked.value = !liked.value
  count.value = Math.max(0, count.value + (liked.value ? 1 : -1))
  try {
    const state = await postsApi.toggleLike(props.slug)
    liked.value = state.liked
    count.value = state.like_count
  } catch {
    liked.value = before.liked
    count.value = before.count
    toast.error('操作失败，请稍后再试')
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="like-bar">
    <button
      class="like-btn"
      :class="{ 'is-on': liked }"
      type="button"
      :aria-pressed="liked"
      :disabled="!ready || pending"
      @click="toggle"
    >
      <svg class="cs-ic" aria-hidden="true">
        <use :href="liked ? '#cs-i-heart-fill' : '#cs-i-heart'" />
      </svg>
      <span>{{ label }}</span>
      <span class="like-btn__num">{{ count }}</span>
    </button>
    <p class="like-bar__hint t-caption c-tertiary">
      喜欢不需要登录；同一访客对同一篇只计一次，再点即取消。
    </p>
  </div>
</template>

<style scoped>
.like-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin: 28px 0 8px;
}
.like-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border: 1px solid var(--cs-blurple);
  border-radius: 999px;
  background: transparent;
  color: var(--cs-blurple);
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.18s, color 0.18s, transform 0.12s;
}
.like-btn:hover:not(:disabled) {
  background: var(--cs-blurple);
  color: #fff;
}
.like-btn:active:not(:disabled) {
  transform: scale(0.97);
}
.like-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.like-btn.is-on {
  background: var(--cs-blurple);
  color: #fff;
}
.like-btn__num {
  font-variant-numeric: tabular-nums;
  opacity: 0.85;
}
.like-bar__hint {
  margin: 0;
}
</style>
