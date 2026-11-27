<script setup lang="ts">
import { computed, ref } from 'vue'

import type { Comment } from '@/api/types'
import { formatDateTime, initials } from '@/utils/format'
import { useToastStore } from '@/stores/toast'
import CommentForm from './CommentForm.vue'

const props = defineProps<{ comments: Comment[]; postId: number; allowAnonymous: boolean }>()
const emit = defineEmits<{ submitted: [] }>()

const toast = useToastStore()
const replyTo = ref<Comment | null>(null)
const replyOpen = ref(false)

const total = computed(() =>
  props.comments.reduce((sum, item) => sum + 1 + (item.replies?.length ?? 0), 0),
)

function startReply(comment: Comment): void {
  replyTo.value = comment
  replyOpen.value = true
}

function onSubmitted(): void {
  replyOpen.value = false
  replyTo.value = null
  toast.success('评论已提交，等待审核')
  emit('submitted')
}
</script>

<template>
  <section class="stack stack-3" aria-label="评论">
    <div class="row row--between wrap">
      <h2 class="t-headline">评论 <span class="c-tertiary" style="font-size: 15px">{{ total }}</span></h2>
      <button v-if="!replyOpen" class="btn btn--ghost btn--sm" type="button" @click="replyOpen = true">
        写下你的想法
      </button>
    </div>

    <div v-if="replyOpen" class="card card--flat">
      <CommentForm
        :post-id="postId"
        :parent-id="replyTo?.id ?? null"
        :reply-to-name="replyTo?.author_name ?? ''"
        @submitted="onSubmitted"
        @cancel="replyOpen = false; replyTo = null"
      />
    </div>

    <p v-if="!comments.length" class="t-callout c-tertiary" style="padding: var(--s-3) 0">
      还没有评论。成为第一个留言的人。
    </p>

    <ol v-else class="comment-list">
      <li v-for="comment in comments" :key="comment.id" class="comment">
        <div class="comment__avatar" aria-hidden="true">{{ initials(comment.author_name) }}</div>
        <div class="comment__body">
          <div class="comment__head">
            <a
              v-if="comment.website"
              class="comment__author"
              :href="comment.website"
              target="_blank"
              rel="noopener noreferrer nofollow"
            >
              {{ comment.author_name }}
            </a>
            <span v-else class="comment__author">{{ comment.author_name }}</span>
            <time class="comment__time" :datetime="comment.created_at">{{ formatDateTime(comment.created_at) }}</time>
            <span v-if="comment.status === 'pending'" class="badge badge--pending">待审核</span>
          </div>
          <!-- content is escaped server-side and newlines become <br> -->
          <div class="comment__content" v-html="comment.content" />
          <div class="comment__actions">
            <button class="comment__action" type="button" @click="startReply(comment)">回复</button>
          </div>

          <div v-if="comment.replies?.length" class="comment__replies">
            <div v-for="reply in comment.replies" :key="reply.id" class="comment">
              <div class="comment__avatar" aria-hidden="true">{{ initials(reply.author_name) }}</div>
              <div class="comment__body">
                <div class="comment__head">
                  <span class="comment__author">{{ reply.author_name }}</span>
                  <time class="comment__time" :datetime="reply.created_at">{{ formatDateTime(reply.created_at) }}</time>
                  <span v-if="reply.status === 'pending'" class="badge badge--pending">待审核</span>
                </div>
                <div class="comment__content" v-html="reply.content" />
              </div>
            </div>
          </div>
        </div>
      </li>
    </ol>
  </section>
</template>
