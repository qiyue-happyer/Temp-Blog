import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastKind = 'info' | 'success' | 'error'

export interface ToastItem {
  id: number
  kind: ToastKind
  message: string
}

let seed = 0

/** Minimal toast queue rendered by AppToast. */
export const useToastStore = defineStore('toast', () => {
  const items = ref<ToastItem[]>([])

  function push(message: string, kind: ToastKind = 'info', duration = 3200): void {
    const id = ++seed
    items.value = [...items.value, { id, kind, message }]
    window.setTimeout(() => dismiss(id), duration)
  }

  function dismiss(id: number): void {
    items.value = items.value.filter((item) => item.id !== id)
  }

  return {
    items,
    dismiss,
    success: (message: string) => push(message, 'success'),
    error: (message: string) => push(message, 'error', 4200),
    info: (message: string) => push(message, 'info'),
  }
})
