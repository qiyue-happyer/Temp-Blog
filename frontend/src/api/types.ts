/** Shared API types - mirror of the FastAPI Pydantic schemas. */

export interface PageMeta {
  page: number
  size: number
  total: number
  pages: number
}

export interface Page<T> {
  items: T[]
  meta: PageMeta
}

export interface User {
  id: number
  username: string
  email: string | null
  last_login_at: string | null
}

export interface GateState {
  site_public: boolean
  allow_anonymous_read: boolean
  allow_anonymous_write: boolean
  sources: Record<string, 'env' | 'database'>
  env_defaults: Record<string, boolean>
}

export interface ScheduledTask {
  task: 'backup' | 'disk-check'
  name: string
  enabled: boolean
  state: string
}

export interface ScheduledTasks {
  supported: boolean
  tasks: ScheduledTask[]
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface Tag {
  id: number
  name: string
  slug: string
  post_count?: number
}

export interface TocItem {
  level?: number
  text: string
  id: string
  children?: TocItem[]
}

export type PostStatus = 'draft' | 'scheduled' | 'published'

export interface PostListItem {
  id: number
  slug: string
  title: string
  summary: string | null
  cover_url: string | null
  status: PostStatus
  is_pinned: boolean
  sort_weight: number
  view_count: number
  like_count: number
  word_count: number
  reading_min: number
  published_at: string | null
  created_at: string
  updated_at: string
  tags: Tag[]
  comment_count: number
}

export interface PostDetail extends PostListItem {
  content_html: string
  content_md?: string | null
  toc: TocItem[]
}

export interface PostPayload {
  title: string
  slug?: string | null
  summary?: string | null
  content_md: string
  cover_url?: string | null
  status: PostStatus
  is_pinned: boolean
  sort_weight: number
  tags: string[]
  published_at?: string | null
}

export interface AdjacentPosts {
  prev: PostListItem | null
  next: PostListItem | null
}

export type CommentStatus = 'pending' | 'approved' | 'spam'

export interface Comment {
  id: number
  post_id: number
  parent_id: number | null
  author_name: string
  website: string | null
  content: string
  status: CommentStatus
  created_at: string
  replies: Comment[]
}

export interface CommentAdmin extends Comment {
  email: string | null
  ip: string | null
  user_agent: string | null
  post_title: string | null
  post_slug: string | null
}

export interface CommentPayload {
  post_id: number
  parent_id?: number | null
  author_name: string
  email?: string | null
  website?: string | null
  content: string
}

export interface Media {
  id: number
  filename: string
  url: string
  thumb_url: string | null
  mime_type: string
  size_bytes: number
  width: number | null
  height: number | null
  ref_count: number
  uploaded_at: string
}

export interface FriendLink {
  id: number
  name: string
  url: string
  avatar: string | null
  description: string | null
  sort_weight: number
  is_visible: boolean
}

export interface FriendLinkPayload {
  name: string
  url: string
  avatar?: string | null
  description?: string | null
  sort_weight: number
  is_visible: boolean
}

export interface NavLink {
  label: string
  to: string
}

export interface SocialLink {
  label: string
  url: string
}

export interface SiteConfig {
  title: string
  subtitle: string
  description: string
  keywords: string
  footer_text: string
  copyright: string
  icp: string
  author: string
  avatar: string
  favicon: string
  default_og_image: string
  social_links: SocialLink[]
  nav_links: NavLink[]
  theme: Record<string, unknown>
  hero_title: string
  hero_kicker: string
  hero_lead: string
  hero_cta_primary: string
  hero_cta_secondary: string
  posts_per_page: number
  comments_enabled: boolean
  public: boolean
  allow_anonymous_read: boolean
  allow_anonymous_write: boolean
}

export interface AboutContent {
  content_md: string
  content_html: string
  updated_at: string | null
}

export interface SearchHit {
  id: number
  slug: string
  title: string
  snippet: string
  published_at: string | null
  tags: Tag[]
  score: number
}

export interface SearchResponse {
  q: string
  total: number
  items: SearchHit[]
  took_ms: number
}

export interface ArchivePost {
  id: number
  slug: string
  title: string
  published_at: string
}

export interface ArchiveMonth {
  month: number
  count: number
  posts: ArchivePost[]
}

export interface ArchiveYear {
  year: number
  months: ArchiveMonth[]
}

export interface LikeState {
  liked: boolean
  like_count: number
}

/** 首页「信息条 + 侧栏」用的公开汇总，后端只统计已发布文章。 */
export interface SiteOverview {
  post_count: number
  tag_count: number
  total_views: number
  total_likes: number
  total_words: number
  first_published: string | null
  latest_published: string | null
  tags: Tag[]
  months: { year: number; month: number; count: number }[]
}

export interface Health {
  status: string
  time: string
  database: string
}

export interface DriveFile {
  id: number
  filename: string
  url: string
  mime_type: string
  ext: string
  size_bytes: number
  sha256: string
  is_public: boolean
  is_image: boolean
  download_count: number
  remark: string | null
  created_at: string
  updated_at: string
}

export interface DriveStats {
  total_bytes: number
  file_count: number
  public_bytes: number
  public_count: number
  max_upload_mb: number
}

/** 一次打包能带上的内容：database 恒有，media/drive 视目录是否为空。 */
export type BackupInclude = 'database' | 'media' | 'drive'

export interface BackupEntry {
  filename: string
  size_bytes: number
  created_at: string
  includes: BackupInclude[]
}

export interface BackupOverview {
  supported: boolean
  root: string
  keep: number
  database: string
  mysqldump: boolean
  media_bytes: number
  drive_bytes: number
  items: BackupEntry[]
}

export interface BackupCreated {
  filename: string
  size_bytes: number
  created_at: string
  duration_ms: number
  includes: BackupInclude[]
  warnings: string[]
}

/** 阅读统计：series 已按天补零，直接喂给图表即可。 */
export interface DailyViews {
  day: string
  views: number
}

export interface TopPost {
  id: number
  title: string
  slug: string
  views: number
}

export interface AnalyticsOverview {
  total_reads: number
  total_views: number
  recent_views: number
  published_posts: number
  window_days: number
  series: DailyViews[]
  top_posts: TopPost[]
}
