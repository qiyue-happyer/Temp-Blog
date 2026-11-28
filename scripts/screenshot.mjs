/**
 * Headless Chrome screenshot driver (CDP over WebSocket).
 *
 * Usage: node screenshot.mjs <baseUrl> <outDir> [--login user]   口令走 PURIN_PASSWORD
 *
 * Logs in through the real /api/v1/auth/login endpoint so that the HttpOnly
 * refresh cookie + in-memory access token behave exactly like a browser.
 */
import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

import { parseLogin, withoutLogin } from './credentials.mjs'

const positional = withoutLogin(process.argv.slice(2)).filter((a) => !a.startsWith('--'))
const [baseUrl, outDir] = positional
if (!baseUrl || !outDir) {
  console.error('usage: node screenshot.mjs <baseUrl> <outDir> [--login user]')
  process.exit(1)
}

const credentials = parseLogin()

const mobile = process.argv.includes('--mobile')
const PREFIX = mobile ? 'm-' : ''

const CDP_PORT = 9222

async function httpJson(path) {
  const res = await fetch(`http://127.0.0.1:${CDP_PORT}${path}`)
  return res.json()
}

class Cdp {
  constructor(ws) {
    this.ws = ws
    this.id = 0
    this.pending = new Map()
    this.listeners = new Map()
    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(event.data)
      if (msg.id != null) {
        const entry = this.pending.get(msg.id)
        if (entry) {
          this.pending.delete(msg.id)
          msg.error ? entry.reject(new Error(JSON.stringify(msg.error))) : entry.resolve(msg.result)
        }
        return
      }
      const handlers = this.listeners.get(msg.method) ?? []
      for (const handler of handlers) handler(msg.params)
    })
  }

  send(method, params = {}, sessionId) {
    const id = ++this.id
    this.ws.send(JSON.stringify({ id, method, params, sessionId }))
    return new Promise((resolve, reject) => this.pending.set(id, { resolve, reject }))
  }

  on(method, handler) {
    const list = this.listeners.get(method) ?? []
    list.push(handler)
    this.listeners.set(method, list)
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const pages = [
  ['home', '/'],
  ['post', '/posts/markdown'],
  ['archive', '/archive'],
  ['tags', '/tags'],
  ['tag-detail', '/tags/Markdown'],
  ['search', '/search?q=markdown'],
  ['about', '/about'],
  ['links', '/links'],
  ['login', '/login'],
  ['notfound', '/no-such-page'],
  ['admin-dashboard', '/admin'],
  ['admin-posts', '/admin/posts'],
  ['admin-post-new', '/admin/posts/new'],
  ['admin-post-edit', '/admin/posts/1/edit'],
  ['admin-trash', '/admin/posts/trash'],
  ['admin-comments', '/admin/comments'],
  ['admin-media', '/admin/media'],
  ['admin-tags', '/admin/tags'],
  ['admin-links', '/admin/links'],
  ['admin-settings', '/admin/settings'],
]

const version = await httpJson('/json/version')
const browser = new Cdp(new WebSocket(version.webSocketDebuggerUrl))
await new Promise((resolve) => browser.ws.addEventListener('open', resolve))

const { targetId } = await browser.send('Target.createTarget', { url: 'about:blank' })
const { sessionId } = await browser.send('Target.attachToTarget', { targetId, flatten: true })

await browser.send('Page.enable', {}, sessionId)
await browser.send('Runtime.enable', {}, sessionId)
await browser.send('Emulation.setDeviceMetricsOverride', {
  width: mobile ? 390 : 1440,
  height: mobile ? 844 : 900,
  deviceScaleFactor: 2,
  mobile,
}, sessionId)

await mkdir(outDir, { recursive: true })

/** Navigate and wait until the SPA has painted (network quiet + rAF settle). */
async function goto(url) {
  const loaded = new Promise((resolve) => {
    const handler = () => {
      browser.listeners.set('Page.loadEventFired', (browser.listeners.get('Page.loadEventFired') ?? []).filter((h) => h !== handler))
      resolve()
    }
    browser.on('Page.loadEventFired', handler)
  })
  await browser.send('Page.navigate', { url }, sessionId)
  await loaded
  await sleep(1200)
}

async function evaluate(expression) {
  const result = await browser.send(
    'Runtime.evaluate',
    { expression, awaitPromise: true, returnByValue: true },
    sessionId,
  )
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text)
  return result.result.value
}

await goto(baseUrl)

if (credentials) {
  const outcome = await evaluate(`(async () => {
    const res = await fetch('${baseUrl.replace(/\/$/, '')}/api/v1/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify(${JSON.stringify(credentials)}),
    })
    return res.status + ':' + (res.ok ? 'ok' : await res.text())
  })()`)
  console.log('[login]', outcome)
  // Reload so the SPA bootstraps its session from the refresh cookie.
  await goto(baseUrl)
}

for (const [name, path] of pages) {
  await goto(`${baseUrl.replace(/\/$/, '')}${path}`)
  const title = await evaluate('document.title')
  const shot = await browser.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false }, sessionId)
  await writeFile(join(outDir, `${PREFIX}${name}.png`), Buffer.from(shot.data, 'base64'))
  console.log(`[shot] ${(PREFIX + name).padEnd(16)} ${path.padEnd(22)} title=${title}`)
}

await browser.send('Target.closeTarget', { targetId })
process.exit(0)
