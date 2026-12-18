import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { siteApi } from '@/api'
import type { SiteConfig } from '@/api/types'

/** Default placeholder config, used before /site/config answers. */
const FALLBACK: SiteConfig = {
  title: '未命名博客',
  subtitle: '',
  description: '',
  keywords: '',
  footer_text: '',
  copyright: '',
  icp: '',
  author: '',
  avatar: '',
  favicon: '',
  default_og_image: '',
  social_links: [],
  nav_links: [],
  theme: {},
  hero_title: '',
  hero_kicker: '',
  hero_lead: '',
  hero_cta_primary: '',
  hero_cta_secondary: '',
  posts_per_page: 8,
  comments_enabled: true,
  public: false,
  allow_anonymous_read: false,
  allow_anonymous_write: false,
}

export const useSiteStore = defineStore('site', () => {
  const config = ref<SiteConfig>({ ...FALLBACK })
  const loaded = ref(false)
  const loading = ref(false)

  const title = computed(() => config.value.title || FALLBACK.title)
  const navLinks = computed(() => config.value.nav_links ?? [])
  const socialLinks = computed(() => config.value.social_links ?? [])

  /** The public can browse without signing in. */
  const isPublicRead = computed(
    () => config.value.public && config.value.allow_anonymous_read,
  )
  const isPublicWrite = computed(
    () => config.value.public && config.value.allow_anonymous_write,
  )

  async function load(force = false): Promise<void> {
    if (loading.value) return
    if (loaded.value && !force) return
    loading.value = true
    try {
      const data = await siteApi.config()
      config.value = { ...FALLBACK, ...data }
      applyBranding()
    } catch {
      /* keep the fallback so the shell still renders */
    } finally {
      loading.value = false
      loaded.value = true
    }
  }

  /** Mirror branding into <head> and CSS custom properties. */
  function applyBranding(): void {
    document.documentElement.dataset.siteTitle = title.value
    document.title = title.value

    if (config.value.favicon) {
      let link = document.head.querySelector<HTMLLinkElement>('link[rel="icon"]')
      if (!link) {
        link = document.createElement('link')
        link.rel = 'icon'
        document.head.appendChild(link)
      }
      link.href = config.value.favicon
    }
    if (config.value.description) {
      let tag = document.head.querySelector<HTMLMetaElement>('meta[name="description"]')
      if (!tag) {
        tag = document.createElement('meta')
        tag.name = 'description'
        document.head.appendChild(tag)
      }
      tag.content = config.value.description
    }
    syncFeedLink()
  }

  /**
   * Private stage must NOT advertise the feed: a subscriber would keep polling
   * and cache full text, so an accidental gate slip would leak history
   * (计划书 4 章 / 11 章验收清单). Only add it once anonymous read is allowed.
   */
  function syncFeedLink(): void {
    const selector = 'link[rel="alternate"][type="application/rss+xml"]'
    const existing = document.head.querySelector<HTMLLinkElement>(selector)
    if (!isPublicRead.value) {
      existing?.remove()
      return
    }
    const link = existing ?? document.createElement('link')
    if (!existing) {
      link.rel = 'alternate'
      link.type = 'application/rss+xml'
      link.title = 'RSS'
      document.head.appendChild(link)
    }
    link.href = `${window.location.origin}/rss.xml`
  }

  /** Adopt a config payload (e.g. the response of PUT /site/config). */
  function applyConfig(data: SiteConfig): void {
    config.value = { ...FALLBACK, ...data }
    applyBranding()
  }

  async function save(payload: Partial<SiteConfig>): Promise<void> {
    const data = await siteApi.updateConfig(payload)
    applyConfig(data)
  }

  return {
    config,
    loaded,
    loading,
    title,
    navLinks,
    socialLinks,
    isPublicRead,
    isPublicWrite,
    load,
    save,
    applyConfig,
    applyBranding,
  }
})
