<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { postsApi } from '@/api'
import type { PostListItem } from '@/api/types'
import { useToastStore } from '@/stores/toast'

/**
 * 首页底部的两个小工具：随机漫步与「喜欢」。
 *
 * 喜欢不再是一个写死的数字（原先是 `128 + 1`）：它现在落在 `posts.like_count`
 * 上，由 `post_likes` 明细表物化而来，同一访客（按 IP 哈希）对同一篇只能投一票，
 * 再点就是取消。首页卡片没有单独的喜欢按钮，所以这里操作的是列表里的第一篇——
 * 也就是读者刚看完的那篇。
 */
const props = defineProps<{ posts: PostListItem[] }>()
const emit = defineEmits<{
  random: [post: PostListItem]
  /**
   * 喜欢数变了。
   *
   * 按钮自己维护一份计数是为了点下去立刻有反馈，但卡片封面上的 ♥ 角标和
   * 首页统计条读的是列表里的 post 对象。不往上抛的话，同一次点击会让
   * 「按钮说 1、角标还是空」并存，直到刷新页面才对上。
   */
  likeChange: [post: PostListItem, likeCount: number]
}>()

const toast = useToastStore()

const liked = ref(false)
const likeCount = ref(0)
const pending = ref(false)
/** 只对当前展示的第一篇生效：它是读者视线停留的那一篇。 */
const target = computed(() => props.posts[0] ?? null)

function syncFrom(post: PostListItem | null): void {
  likeCount.value = post?.like_count ?? 0
}

async function loadState(): Promise<void> {
  const post = target.value
  if (!post) return
  syncFrom(post)
  liked.value = false
  try {
    const state = await postsApi.likeState(post.slug)
    liked.value = state.liked
    likeCount.value = state.like_count
  } catch {
    // 未公开站点或接口不可用时保持 0，按钮仍可点（点击时会再报一次）。
  }
}

async function toggleLike(): Promise<void> {
  const post = target.value
  if (!post || pending.value) return
  pending.value = true
  // 乐观更新：点下去立刻有反馈，失败再回滚。
  const before = { liked: liked.value, count: likeCount.value }
  liked.value = !liked.value
  likeCount.value = Math.max(0, likeCount.value + (liked.value ? 1 : -1))
  emit('likeChange', post, likeCount.value)
  try {
    const state = await postsApi.toggleLike(post.slug)
    liked.value = state.liked
    likeCount.value = state.like_count
    emit('likeChange', post, state.like_count)
  } catch {
    liked.value = before.liked
    likeCount.value = before.count
    emit('likeChange', post, before.count)
    toast.error('喜欢失败，请稍后再试')
  } finally {
    pending.value = false
  }
}

function randomWalk(): void {
  if (!props.posts.length) return
  const pick = props.posts[Math.floor(Math.random() * props.posts.length)]
  emit('random', pick)
}

watch(() => props.posts, loadState, { immediate: false })
onMounted(loadState)
</script>

<template>
  <div class="cs-tools">
    <button class="cs-tool" type="button" @click="randomWalk">
      <svg class="cs-ic cs-ic--sm" aria-hidden="true"><use href="#cs-i-shuffle" /></svg>
      <span>随机漫步</span>
    </button>
    <button
      class="cs-tool cs-tool--like"
      :class="{ 'is-on': liked }"
      type="button"
      :aria-pressed="liked"
      :disabled="!target || pending"
      @click="toggleLike"
    >
      <svg class="cs-ic cs-ic--sm" aria-hidden="true">
        <use :href="liked ? '#cs-i-heart-fill' : '#cs-i-heart'" />
      </svg>
      <span>{{ liked ? '已喜欢' : '喜欢' }} <i class="cs-dot" /> {{ likeCount }}</span>
    </button>
  </div>
</template>

<style scoped>
.cs-tools {
  display: flex;
  gap: 12px;
  margin: 0 0 20px;
  flex-wrap: wrap;
}
.cs-tool {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--cs-blurple);
  color: var(--cs-blurple);
  background: transparent;
  border-radius: 999px;
  padding: 9px 18px;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.18s, color 0.18s;
}
.cs-tool:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}
.cs-tool:hover:not(:disabled) {
  background: var(--cs-blurple);
  color: #fff;
}
.cs-tool--like.is-on {
  background: var(--cs-blurple);
  color: #fff;
}
</style>
