/** Small DOM helpers shared by views and components. */

export function applyDocumentTitle(title?: string | null): void {
  const siteTitle = document.documentElement.dataset.siteTitle || ''
  if (!title) {
    document.title = siteTitle || document.title
    return
  }
  document.title = siteTitle ? `${title} · ${siteTitle}` : title
}

export function setMeta(name: string, content: string, attr: 'name' | 'property' = 'name'): void {
  let tag = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${name}"]`)
  if (!content) {
    tag?.remove()
    return
  }
  if (!tag) {
    tag = document.createElement('meta')
    tag.setAttribute(attr, name)
    document.head.appendChild(tag)
  }
  tag.setAttribute('content', content)
}

export function setCanonical(href: string): void {
  let link = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
  if (!href) {
    link?.remove()
    return
  }
  if (!link) {
    link = document.createElement('link')
    link.rel = 'canonical'
    document.head.appendChild(link)
  }
  link.href = href
}

export function setJsonLd(id: string, data: unknown | null): void {
  const existing = document.getElementById(id)
  if (!data) {
    existing?.remove()
    return
  }
  const script = (existing as HTMLScriptElement | null) ?? document.createElement('script')
  script.id = id
  script.setAttribute('type', 'application/ld+json')
  script.textContent = JSON.stringify(data)
  if (!existing) document.head.appendChild(script)
}

export function absoluteUrl(path: string): string {
  if (!path) return ''
  if (/^https?:\/\//i.test(path)) return path
  return new URL(path, window.location.origin).toString()
}

/** Copy text to clipboard, with a legacy fallback for non-secure contexts. */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
      return true
    }
    const area = document.createElement('textarea')
    area.value = text
    area.style.position = 'fixed'
    area.style.opacity = '0'
    document.body.appendChild(area)
    area.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(area)
    return ok
  } catch {
    return false
  }
}

/** Observation helper: reveal elements once, then unobserve. */
export function observeReveals(root: ParentNode = document): () => void {
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  const nodes = Array.from(root.querySelectorAll<HTMLElement>('.reveal'))

  if (motionQuery.matches || !('IntersectionObserver' in window)) {
    nodes.forEach((node) => node.classList.add('is-visible'))
    return () => undefined
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        entry.target.classList.add('is-visible')
        observer.unobserve(entry.target)
      })
    },
    { rootMargin: '0px 0px -8% 0px', threshold: 0.08 },
  )

  nodes.forEach((node) => {
    if (node.classList.contains('is-visible')) return
    observer.observe(node)
  })

  return () => observer.disconnect()
}
