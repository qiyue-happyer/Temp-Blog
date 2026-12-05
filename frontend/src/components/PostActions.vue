<script setup lang="ts">
import { computed, ref } from 'vue'
import type { PostListItem } from '@/api/types'

const props = defineProps<{ posts: PostListItem[] }>()
const emit = defineEmits<{ random: [post: PostListItem] }>()

const liked = ref(false)
const likeCount = computed(() => 128 + (liked.value ? 1 : 0))

function randomWalk(): void {
  if (!props.posts.length) return
  const pick = props.posts[Math.floor(Math.random() * props.posts.length)]
  emit('random', pick)
}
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
      @click="liked = !liked"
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
.cs-tool:hover {
  background: var(--cs-blurple);
  color: #fff;
}
.cs-tool--like.is-on {
  background: var(--cs-blurple);
  color: #fff;
}
</style>
