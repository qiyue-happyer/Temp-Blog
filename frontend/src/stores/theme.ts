import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export type ThemeMode = 'auto' | 'light' | 'dark'

const STORAGE_KEY = 'purin.theme'

function systemPrefersDark(): boolean {
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

/**
 * Theme is driven by ``html[data-theme]``.  ``auto`` removes the attribute so
 * the ``prefers-color-scheme`` media query in tokens.css takes over.
 */
export const useThemeStore = defineStore('theme', () => {
  const mode = ref<ThemeMode>('auto')
  const isDark = ref(false)

  function resolve(): void {
    isDark.value = mode.value === 'auto' ? systemPrefersDark() : mode.value === 'dark'
  }

  function apply(): void {
    const root = document.documentElement
    if (mode.value === 'auto') {
      root.removeAttribute('data-theme')
    } else {
      root.dataset.theme = mode.value
    }
    resolve()
  }

  function set(next: ThemeMode): void {
    mode.value = next
    apply()
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      /* ignore */
    }
  }

  function toggle(): void {
    set(isDark.value ? 'light' : 'dark')
  }

  function init(): void {
    // Both branches assign before the value is read; no initializer needed.
    let stored: string | null
    try {
      stored = localStorage.getItem(STORAGE_KEY)
    } catch {
      stored = null
    }
    mode.value = stored === 'light' || stored === 'dark' ? stored : 'auto'
    apply()

    const query = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => {
      if (mode.value === 'auto') resolve()
    }
    if (query.addEventListener) {
      query.addEventListener('change', onChange)
    } else {
      query.addListener(onChange)
    }
    watch(mode, resolve)
  }

  return { mode, isDark, init, set, toggle }
})
