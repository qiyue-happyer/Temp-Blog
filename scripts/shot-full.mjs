/**
 * Full-page screenshot driver (captureBeyondViewport).
 *
 * Usage: node shot-full.mjs <baseUrl> <outDir> <path...> [--login user pass] [--mobile]
 */
import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

const argv = process.argv.slice(2)
const flags = new Set(argv.filter((a) => a.startsWith('--')))
const positional = []
for (let i = 0; i < argv.length; i += 1) {
  const arg = argv[i]
  if (arg === '--login') {
    i += 2
    continue
  }
  if (arg.startsWith('--')) continue
  positional.push(arg)
}

const [baseUrl, outDir, ...paths] = positional
const loginIndex = argv.indexOf('--login')
const credentials =
  loginIndex >= 0 ? { username: argv[loginIndex + 1], password: argv[loginIndex + 2] } : null
const mobile = flags.has('--mobile')
const dark = flags.has('--dark')
const light = flags.has('--light')

const CDP_PORT = 9222
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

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
      for (const handler of this.listeners.get(msg.method) ?? []) handler(msg.params)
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
  await sleep(1400)
  // force all reveal animations to settle
  await browser.send('Runtime.evaluate', { expression: "document.querySelectorAll('.reveal').forEach(n => n.classList.add('is-visible'))" }, sessionId)
  await sleep(700)
}

async function evaluate(expression) {
  const result = await browser.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, sessionId)
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text)
  return result.result.value
}

await goto(baseUrl)
if (dark || light) {
  await evaluate(`localStorage.setItem('purin.theme', '${dark ? 'dark' : 'light'}')`)
  await goto(baseUrl)
}
if (credentials) {
  const outcome = await evaluate(`(async () => {
    const res = await fetch('${baseUrl.replace(/\/$/, '')}/api/v1/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
      body: JSON.stringify(${JSON.stringify(credentials)}),
    })
    return res.status + ':' + (res.ok ? 'ok' : await res.text())
  })()`)
  console.log('[login]', outcome)
  await goto(baseUrl)
}

for (const path of paths) {
  const name = (mobile ? 'full-m-' : dark ? 'full-d-' : light ? 'full-l-' : 'full-') + path.replace(/[^\w]+/g, '_').replace(/^_|_$/g, '') || 'root'
  await goto(`${baseUrl.replace(/\/$/, '')}${path}`)
  const metrics = await browser.send('Page.getLayoutMetrics', {}, sessionId)
  const height = Math.min(Math.ceil(metrics.cssContentSize.height), 12000)
  const shot = await browser.send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: mobile ? 390 : 1440, height, scale: 2 },
  }, sessionId)
  await writeFile(join(outDir, `${name}.png`), Buffer.from(shot.data, 'base64'))
  console.log(`[full] ${name} height=${height}`)
}

await browser.send('Target.closeTarget', { targetId })
process.exit(0)
