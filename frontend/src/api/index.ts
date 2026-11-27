/** Typed endpoint helpers - one function per documented route. */

import { http } from './http'
import type {
  AboutContent,
  AdjacentPosts,
  ArchiveYear,
  Comment,
  CommentAdmin,
  CommentPayload,
  CommentStatus,
  FriendLink,
  FriendLinkPayload,
  Media,
  Page,
  PostDetail,
  PostListItem,
  PostPayload,
  PostStatus,
  SearchResponse,
  SiteConfig,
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

export const feedApi = {
  archives: () => http.get<ArchiveYear[]>('/archives').then((r) => r.data),
  health: () => http.get<{ status: string }>('/health').then((r) => r.data),
}
