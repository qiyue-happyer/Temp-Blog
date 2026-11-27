<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import MarkdownIt from 'markdown-it'

import AppButton from './AppButton.vue'
import ImageUploader from './ImageUploader.vue'
import { errorMessage } from '@/api/http'
import { useToastStore } from '@/stores/toast'

/**
 * Split-pane Markdown editor.
 *  - Cmd/Ctrl+S saves, Cmd/Ctrl+Enter publishes
 *  - paste an image to upload it and insert the Markdown link
 *  - autosave is owned by the parent (emits + a 30s timer)
 *  - F11-like fullscreen toggle works without the browser chrome
 */
const props = withDefaults(
  defineProps<{
    modelValue: string
    saving?: boolean
    lastSaved?: string | null
  }>(),
  { saving: false, lastSaved: null },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  save: []
  publish: []
  dirty: []
}>()

const toast = useToastStore()
const md = new MarkdownIt({ html: false, linkify: true, breaks: true })

const pane = ref<HTMLElement | null>(null)
const textarea = ref<HTMLTextAreaElement | null>(null)
const fullscreen = ref(false)
const previewOpen = ref(true)
const pickerOpen = ref(false)
const uploadingImage = ref(false)

const html = computed(() => md.render(props.modelValue || ''))

function update(value: string): void {
  emit('update:modelValue', value)
  emit('dirty')
}

function insertAtCursor(snippet: string): void {
  const area = textarea.value
  if (!area) {
    update(`${props.modelValue}\n${snippet}`)
    return
  }
  const start = area.selectionStart ?? props.modelValue.length
  const end = area.selectionEnd ?? start
  const before = props.modelValue.slice(0, start)
  const after = props.modelValue.slice(end)
  update(`${before}${snippet}${after}`)
  window.requestAnimationFrame(() => {
    area.focus()
    const caret = start + snippet.length
    area.setSelectionRange(caret, caret)
  })
}

function onKeydown(event: KeyboardEvent): void {
  const meta = event.ctrlKey || event.metaKey
  if (!meta) {
    if (event.key === 'Tab') {
      event.preventDefault()
      insertAtCursor('  ')
    }
    return
  }
  if (event.key.toLowerCase() === 's') {
    event.preventDefault()
    emit('save')
  } else if (event.key === 'Enter') {
    event.preventDefault()
    emit('publish')
  }
}

async function onPaste(event: ClipboardEvent): Promise<void> {
  const items = Array.from(event.clipboardData?.items ?? [])
  const image = items.find((item) => item.type.startsWith('image/'))
  if (!image) return
  const file = image.getAsFile()
  if (!file) return
  event.preventDefault()
  uploadingImage.value = true
  try {
    const { mediaApi } = await import('@/api')
    const uploaded = await mediaApi.upload(file)
    insertAtCursor(`\n![${uploaded.filename}](${uploaded.url})\n`)
    toast.success('图片已上传')
  } catch (error) {
    toast.error(errorMessage(error, '图片上传失败'))
  } finally {
    uploadingImage.value = false
  }
}

function onPicked(url: string): void {
  insertAtCursor(`\n![](${url})\n`)
}

function toggleFullscreen(): void {
  fullscreen.value = !fullscreen.value
  document.body.style.overflow = fullscreen.value ? 'hidden' : ''
}

function isWideLayout(): boolean {
  return window.innerWidth > 1100
}

onMounted(() => {
  previewOpen.value = isWideLayout()
})

onBeforeUnmount(() => {
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="editor-shell">
    <div class="editor-toolbar">
      <div class="row" style="gap: 4px">
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('**粗体**')">B</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('*斜体*')">I</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('## ')">H2</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('\n```\n\n```\n')">代码</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('\n> ')">引用</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="insertAtCursor('\n- ')">列表</AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="pickerOpen = true">图片</AppButton>
      </div>
      <div class="row" style="gap: 10px">
        <span v-if="uploadingImage" class="t-caption c-tertiary">图片上传中…</span>
        <span v-else-if="saving" class="t-caption c-tertiary">保存中…</span>
        <span v-else-if="lastSaved" class="t-caption c-tertiary">{{ lastSaved }}</span>
        <AppButton size="xs" variant="quiet" type="button" @click="previewOpen = !previewOpen">
          {{ previewOpen ? '隐藏预览' : '显示预览' }}
        </AppButton>
        <AppButton size="xs" variant="quiet" type="button" @click="toggleFullscreen">
          {{ fullscreen ? '退出全屏' : '全屏' }}
        </AppButton>
      </div>
    </div>

    <div
      ref="pane"
      class="editor-layout"
      :class="{ 'is-fullscreen': fullscreen, 'is-preview-open': previewOpen }"
    >
      <section class="editor-pane">
        <header class="editor-pane__head">
          <span>Markdown</span>
          <span class="t-caption c-tertiary">{{ modelValue.length }} 字符</span>
        </header>
        <div class="editor-pane__body">
          <textarea
            ref="textarea"
            class="editor-textarea"
            :value="modelValue"
            spellcheck="false"
            placeholder="开始写点什么…（支持 Markdown，Ctrl/Cmd+S 保存，粘贴图片自动上传）"
            @input="update(($event.target as HTMLTextAreaElement).value)"
            @keydown="onKeydown"
            @paste="onPaste"
          />
        </div>
      </section>

      <section v-show="previewOpen" class="editor-pane editor-pane--preview">
        <header class="editor-pane__head">
          <span>预览</span>
        </header>
        <div class="editor-pane__body">
          <div class="markdown-body" v-html="html" />
        </div>
      </section>
    </div>

    <ImageUploader
      :open="pickerOpen"
      return-mode
      @update:open="pickerOpen = $event"
      @picked="onPicked"
    />
  </div>
</template>

<style scoped>
.editor-shell {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-2);
  flex-wrap: wrap;
  padding: 8px 10px;
  background: var(--c-surface);
  border-radius: var(--r-sm);
  box-shadow: var(--shadow-card);
}
</style>
