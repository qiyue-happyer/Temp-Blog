/** Date / number / text formatting helpers (dayjs based). */

import dayjs from 'dayjs'
import 'dayjs/locale/zh-cn'
import relativeTime from 'dayjs/plugin/relativeTime'

dayjs.locale('zh-cn')
dayjs.extend(relativeTime)

export function formatDate(value: string | null | undefined, template = 'YYYY年M月D日'): string {
  if (!value) return '未发布'
  return dayjs(value).format(template)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '-'
  return dayjs(value).format('YYYY-MM-DD HH:mm')
}

export function fromNow(value: string | null | undefined): string {
  if (!value) return '刚刚'
  return dayjs(value).fromNow()
}

export function toLocalInput(value: string | null | undefined): string {
  if (!value) return ''
  return dayjs(value).format('YYYY-MM-DDTHH:mm')
}

export function fromLocalInput(value: string): string | null {
  if (!value) return null
  return dayjs(value).toISOString()
}

export function formatNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}万`
  return String(value)
}

export function formatBytes(bytes: number): string {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  const size = bytes / 1024 ** index
  return `${size >= 10 || index === 0 ? Math.round(size) : size.toFixed(1)} ${units[index]}`
}

export function initials(name: string): string {
  const clean = (name || '?').trim()
  return clean.slice(0, 1)
}

/** Strip HTML tags for meta descriptions and previews. */
export function stripHtml(html: string, limit = 160): string {
  const text = html
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, ' ')
    .trim()
  return text.length > limit ? `${text.slice(0, limit)}…` : text
}

export function readingLabel(minutes: number): string {
  return minutes > 0 ? `${minutes} 分钟阅读` : '不到 1 分钟'
}

export function statusLabel(status: string): string {
  return { draft: '草稿', scheduled: '定时', published: '已发布' }[status] ?? status
}

export function commentStatusLabel(status: string): string {
  return { pending: '待审核', approved: '已通过', spam: '垃圾' }[status] ?? status
}
