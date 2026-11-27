import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { authApi } from '@/api'
import { bindAuthHooks, refreshAccessToken, setAccessToken } from '@/api/http'
import type { User } from '@/api/types'

const STORAGE_KEY = 'purin.auth.hint'

/**
 * Access token only ever lives in memory.  A reload silently re-establishes
 * the session through the HttpOnly refresh cookie, so the UI can tell
 * "logged out" apart from "not yet checked" via `ready`.
 */
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const accessToken = ref<string | null>(null)
  const ready = ref(false)
  const loading = ref(false)

  const isAuthenticated = computed(() => Boolean(user.value && accessToken.value))
  const displayName = computed(() => user.value?.username ?? '')

  function rememberHint(): void {
    try {
      localStorage.setItem(STORAGE_KEY, '1')
    } catch {
      /* storage may be disabled - the hint is a nicety only */
    }
  }

  function forgetHint(): void {
    try {
      localStorage.removeItem(STORAGE_KEY)
    } catch {
      /* ignore */
    }
  }

  function hasHint(): boolean {
    try {
      return localStorage.getItem(STORAGE_KEY) === '1'
    } catch {
      return false
    }
  }

  /** "unknown" means storage is unavailable, so a silent 401 is the only option. */
  function hintState(): 'yes' | 'no' | 'unknown' {
    try {
      return localStorage.getItem(STORAGE_KEY) === '1' ? 'yes' : 'no'
    } catch {
      return 'unknown'
    }
  }

  function setSession(token: string, nextUser: User): void {
    accessToken.value = token
    user.value = nextUser
    setAccessToken(token)
    rememberHint()
  }

  function clearSession(): void {
    accessToken.value = null
    user.value = null
    setAccessToken(null)
  }

  function logoutLocal(): void {
    clearSession()
    forgetHint()
  }

  async function login(username: string, password: string): Promise<void> {
    loading.value = true
    try {
      const data = await authApi.login(username, password)
      setSession(data.access_token, data.user)
    } finally {
      loading.value = false
      ready.value = true
    }
  }

  async function logout(): Promise<void> {
    try {
      await authApi.logout()
    } catch {
      /* a failed logout must still clear the local session */
    } finally {
      logoutLocal()
    }
  }

  /** Called once at boot: reuse the refresh cookie if the browser has one. */
  async function bootstrap(): Promise<void> {
    if (ready.value) return
    // Visitors who never signed in carry no hint; skipping the round-trip keeps
    // the console free of the expected 401 and saves a request on first paint.
    if (hintState() === 'no') {
      clearSession()
      ready.value = true
      return
    }
    loading.value = true
    try {
      const token = await refreshAccessToken()
      if (!token) {
        clearSession()
        return
      }
      const me = await authApi.me()
      setSession(token, me)
    } catch {
      clearSession()
    } finally {
      ready.value = true
      loading.value = false
    }
  }

  async function refreshProfile(): Promise<void> {
    if (!accessToken.value) return
    try {
      user.value = await authApi.me()
    } catch {
      clearSession()
    }
  }

  async function changePassword(oldPassword: string, newPassword: string): Promise<void> {
    await authApi.changePassword(oldPassword, newPassword)
    logoutLocal()
  }

  bindAuthHooks({
    onRefreshed: (token) => {
      accessToken.value = token
    },
    onLost: () => {
      clearSession()
    },
  })

  return {
    user,
    accessToken,
    ready,
    loading,
    isAuthenticated,
    displayName,
    hasHint,
    login,
    logout,
    logoutLocal,
    bootstrap,
    refreshProfile,
    changePassword,
  }
})
