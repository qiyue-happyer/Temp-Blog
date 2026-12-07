/** Typed endpoint helpers - one function per documented route. */

import { http } from './http'
import type {
  AboutContent,
  AdjacentPosts,
  AnalyticsOverview,
  ArchiveYear,
  BackupCreated,
  BackupOverview,
  Comment,
  CommentAdmin,
  CommentPayload,
  CommentStatus,
  DriveFile,
  DriveStats,
  FriendLink,
  FriendLinkPayload,
  GateState,
  LikeState,
  Media,
  Page,
  PostDetail,
  PostListItem,
  PostPayload,
  PostStatus,
  ScheduledTasks,
  SearchResponse,
  SiteConfig,
  SiteOverview,
  Tag,
  TokenResponse,
  User,
} from './types'

export interface PostQuery {
  page?: number
  size?: number
  tag?: string
  q?: string
  /** Admin only - anonymous visitors always get the public stream. */
  status?: PostStatus | 'all'
}

export interface SearchQuery {
  q: string
  tag?: string
  from?: string
  to?: string
  limit?: number
}

export interface CommentAdminQuery {
  status?: CommentStatus | 'all'
  page?: number
  size?: number
  post_id?: number
}

export interface MediaQuery {
  page?: number
  size?: number
  mime?: string
}

export const authApi = {
  login: (username: string, password: string) =>
    http.post<TokenResponse>('/auth/login', { username, password }).then((r) => r.data),
  refresh: () => http.post<TokenResponse>('/auth/refresh', {}).then((r) => r.data),
  logout: () => http.post<void>('/auth/logout', {}).then((r) => r.data),
  me: () => http.get<User>('/auth/me').then((r) => r.data),
  changePassword: (old_password: string, new_password: string) =>
    http.post<void>('/auth/password', { old_password, new_password }).then((r) => r.data),
}

export const postsApi = {
  list: (params: PostQuery = {}) =>
    http.get<Page<PostListItem>>('/posts', { params }).then((r) => r.data),
  trash: (params: { page?: number; size?: number } = {}) =>
    http.get<Page<PostListItem>>('/posts/trash', { params }).then((r) => r.data),
  detail: (slug: string) => http.get<PostDetail>(`/posts/${slug}`).then((r) => r.data),
  byId: (id: number) => http.get<PostDetail>(`/posts/id/${id}`).then((r) => r.data),
  adjacent: (slug: string) =>
    http.get<AdjacentPosts>(`/posts/${slug}/adjacent`).then((r) => r.data),
  related: (slug: string) =>
    http.get<PostListItem[]>(`/posts/${slug}/related`).then((r) => r.data),
  likeState: (slug: string) => http.get<LikeState>(`/posts/${slug}/like`).then((r) => r.data),
  toggleLike: (slug: string) =>
    http.post<LikeState>(`/posts/${slug}/like`, {}).then((r) => r.data),
  create: (payload: PostPayload) =>
    http.post<PostDetail>('/posts', payload).then((r) => r.data),
  update: (id: number, payload: PostPayload) =>
    http.put<PostDetail>(`/posts/${id}`, payload).then((r) => r.data),
  remove: (id: number, permanent = false) =>
    http.delete<void>(`/posts/${id}`, { params: { permanent } }).then((r) => r.data),
  restore: (id: number) =>
    http.post<PostListItem>(`/posts/${id}/restore`, {}).then((r) => r.data),
}

export const tagsApi = {
  list: () => http.get<Tag[]>('/tags').then((r) => r.data),
  create: (payload: { name: string; slug?: string | null }) =>
    http.post<Tag>('/tags', payload).then((r) => r.data),
  update: (id: number, payload: { name: string; slug?: string | null }) =>
    http.put<Tag>(`/tags/${id}`, payload).then((r) => r.data),
  remove: (id: number) => http.delete<void>(`/tags/${id}`).then((r) => r.data),
  merge: (from: number, to: number) =>
    http.post<Tag>('/tags/merge', { from, to }).then((r) => r.data),
}

export const searchApi = {
  search: (params: SearchQuery) =>
    http.get<SearchResponse>('/search', { params }).then((r) => r.data),
}

export const commentsApi = {
  forPost: (postId: number) =>
    http.get<Comment[]>('/comments', { params: { post_id: postId } }).then((r) => r.data),
  create: (payload: CommentPayload) =>
    http.post<Comment>('/comments', payload).then((r) => r.data),
  adminList: (params: CommentAdminQuery = {}) =>
    http.get<Page<CommentAdmin>>('/admin/comments', { params }).then((r) => r.data),
  setStatus: (id: number, status: CommentStatus) =>
    http.patch<CommentAdmin>(`/admin/comments/${id}`, { status }).then((r) => r.data),
  remove: (id: number) => http.delete<void>(`/admin/comments/${id}`).then((r) => r.data),
  bulk: (ids: number[], action: 'approve' | 'pending' | 'spam' | 'delete') =>
    http.post<Record<string, number>>('/admin/comments/bulk', { ids, action }).then((r) => r.data),
}

export const mediaApi = {
  upload: (file: File, onProgress?: (percent: number) => void) => {
    const form = new FormData()
    form.append('file', file)
    return http
      .post<Media>('/media', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
        onUploadProgress: (event) => {
          if (onProgress && event.total) {
            onProgress(Math.round((event.loaded / event.total) * 100))
          }
        },
      })
      .then((r) => r.data)
  },
  list: (params: MediaQuery = {}) =>
    http.get<Page<Media>>('/media', { params }).then((r) => r.data),
  remove: (id: number, force = false) =>
    http.delete<void>(`/media/${id}`, { params: { force } }).then((r) => r.data),
}

export const siteApi = {
  config: () => http.get<SiteConfig>('/site/config').then((r) => r.data),
  updateConfig: (payload: Partial<SiteConfig>) =>
    http.put<SiteConfig>('/site/config', payload).then((r) => r.data),
  about: () => http.get<AboutContent>('/site/about').then((r) => r.data),
  overview: () => http.get<SiteOverview>('/site/overview').then((r) => r.data),
  updateAbout: (content_md: string) =>
    http.put<AboutContent>('/site/about', { content_md }).then((r) => r.data),
  links: (includeHidden = false) =>
    http
      .get<FriendLink[]>('/site/links', { params: { include_hidden: includeHidden } })
      .then((r) => r.data),
  createLink: (payload: FriendLinkPayload) =>
    http.post<FriendLink>('/site/links', payload).then((r) => r.data),
  updateLink: (id: number, payload: FriendLinkPayload) =>
    http.put<FriendLink>(`/site/links/${id}`, payload).then((r) => r.data),
  removeLink: (id: number) => http.delete<void>(`/site/links/${id}`).then((r) => r.data),
}

export const gatesApi = {
  get: () => http.get<GateState>('/admin/gates').then((r) => r.data),
  set: (key: 'site_public' | 'allow_anonymous_read' | 'allow_anonymous_write', enabled: boolean) =>
    http.put<GateState>(`/admin/gates/${key}`, { enabled }).then((r) => r.data),
}

export const feedApi = {
  archives: () => http.get<ArchiveYear[]>('/archives').then((r) => r.data),
  health: () => http.get<{ status: string }>('/health').then((r) => r.data),
}

export const tasksApi = {
  list: () => http.get<ScheduledTasks>('/admin/tasks').then((r) => r.data),
  toggle: (task: 'backup' | 'disk-check', enabled: boolean) =>
    http.put<ScheduledTasks>(`/admin/tasks/${task}`, null, { params: { enabled } }).then((r) => r.data),
}

/** 阅读统计：后台概览页的浏览量卡片与 30 天曲线。 */
export const analyticsApi = {
  overview: () => http.get<AnalyticsOverview>('/admin/analytics/overview').then((r) => r.data),
}

/**
 * 一键打包。``create`` 可能要跑几十秒（mysqldump + 压缩图片），
 * 所以和网盘上传一样关掉全局 20s 超时。
 *
 * ``download`` 必须走 axios 拿 Blob：access token 只存在内存里，
 * 用 <a href> 直链下载带不上 Authorization 头，只会拿到 401。
 */
export const backupApi = {
  list: () => http.get<BackupOverview>('/admin/backup').then((r) => r.data),
  create: (options: { include_media?: boolean; include_drive?: boolean } = {}) =>
    http
      .post<BackupCreated>(
        '/admin/backup',
        { include_media: options.include_media ?? true, include_drive: options.include_drive ?? true },
        { timeout: 0 },
      )
      .then((r) => r.data),
  download: (filename: string) =>
    http
      .get<Blob>(`/admin/backup/${encodeURIComponent(filename)}`, {
        responseType: 'blob',
        timeout: 0,
      })
      .then((r) => r.data),
  remove: (filename: string) =>
    http.delete<void>(`/admin/backup/${encodeURIComponent(filename)}`).then((r) => r.data),
}

export interface DriveQuery {
  page?: number
  size?: number
  q?: string
  visibility?: 'public' | 'private'
}

/**
 * Netdisk.  ``upload`` reports real progress because files can be hundreds of
 * megabytes - a spinner with no feedback would look frozen.
 */
export const driveApi = {
  upload: (
    file: File,
    options: { isPublic?: boolean; onProgress?: (percent: number) => void; signal?: AbortSignal } = {},
  ) => {
    const form = new FormData()
    form.append('file', file)
    return http
      .post<DriveFile>('/admin/drive', form, {
        params: { is_public: options.isPublic ?? false },
        headers: { 'Content-Type': 'multipart/form-data' },
        // 512MB on a slow link takes minutes; the global 20s timeout would abort it.
        timeout: 0,
        signal: options.signal,
        onUploadProgress: (event) => {
          if (options.onProgress && event.total) {
            options.onProgress(Math.round((event.loaded / event.total) * 100))
          }
        },
      })
      .then((r) => r.data)
  },
  adminList: (params: DriveQuery = {}) =>
    http.get<Page<DriveFile>>('/admin/drive', { params }).then((r) => r.data),
  stats: () => http.get<DriveStats>('/admin/drive/stats').then((r) => r.data),
  update: (id: number, payload: { filename?: string; remark?: string | null }) =>
    http.patch<DriveFile>(`/admin/drive/${id}`, payload).then((r) => r.data),
  setShared: (id: number, isPublic: boolean) =>
    http
      .put<DriveFile>(`/admin/drive/${id}/share`, { is_public: isPublic })
      .then((r) => r.data),
  remove: (id: number) => http.delete<void>(`/admin/drive/${id}`).then((r) => r.data),
  publicList: (params: { page?: number; size?: number; q?: string } = {}) =>
    http.get<Page<DriveFile>>('/drive', { params }).then((r) => r.data),
}
