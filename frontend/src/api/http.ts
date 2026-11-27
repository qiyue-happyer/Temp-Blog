/**
 * Axios instance with in-memory access token and a single-flight
 * 401 -> refresh -> replay interceptor.
 *
 * The access token lives only in this module's memory (mirrored into the
 * Pinia auth store).  The refresh token is an HttpOnly cookie scoped to
 * /api/v1/auth, so it is invisible to JavaScript by design.
 */

import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios'

import type { TokenResponse } from './types'

const BASE_URL = '/api/v1'

export const http: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 20000,
  withCredentials: true,
  headers: { Accept: 'application/json' },
})

let accessToken: string | null = null

/** Callbacks wired up by the auth store, so this module stays framework-free. */
let onTokenRefreshed: ((accessToken: string) => void) | null = null
let onAuthLost: (() => void) | null = null
let refreshing: Promise<string | null> | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

export function getAccessToken(): string | null {
  return accessToken
}

export function bindAuthHooks(hooks: {
  onRefreshed: (token: string) => void
  onLost: () => void
}): void {
  onTokenRefreshed = hooks.onRefreshed
  onAuthLost = hooks.onLost
}

/** Perform the refresh handshake. Returns the new access token or null. */
export async function refreshAccessToken(): Promise<string | null> {
  if (refreshing) return refreshing

  refreshing = (async () => {
    try {
      const { data } = await axios.post<TokenResponse>(
        `${BASE_URL}/auth/refresh`,
        {},
        { withCredentials: true, timeout: 20000 },
      )
      accessToken = data.access_token
      onTokenRefreshed?.(data.access_token)
      return data.access_token
    } catch {
      accessToken = null
      return null
    } finally {
      refreshing = null
    }
  })()

  return refreshing
}

/** True for the auth endpoints that must never trigger a refresh loop. */
function isAuthEndpoint(url: string | undefined): boolean {
  if (!url) return false
  return (
    url.includes('/auth/login') ||
    url.includes('/auth/refresh') ||
    url.includes('/auth/logout')
  )
}

http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (accessToken) {
    config.headers.set('Authorization', `Bearer ${accessToken}`)
  }
  return config
})

interface RetriableConfig extends InternalAxiosRequestConfig {
  _retried?: boolean
}

http.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined
    const status = error.response?.status

    if (status === 401 && config && !config._retried && !isAuthEndpoint(config.url)) {
      config._retried = true
      const token = await refreshAccessToken()
      if (token) {
        config.headers.set('Authorization', `Bearer ${token}`)
        return http.request(config)
      }
      onAuthLost?.()
    }

    return Promise.reject(error)
  },
)

/** Turn any thrown error into a human-readable Chinese message. */
export function errorMessage(error: unknown, fallback = '请求失败，请稍后重试'): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string' && detail.trim()) return detail
    if (error.code === 'ECONNABORTED') return '请求超时，请检查网络'
    if (!error.response) return '无法连接服务器'
    if (error.response.status === 413) return '文件超过大小限制'
    return fallback
  }
  if (error instanceof Error && error.message) return error.message
  return fallback
}
