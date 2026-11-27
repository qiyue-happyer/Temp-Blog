/**
 * Probe <head> markers over CDP.
 *
 * Usage: node probe-head.mjs <baseUrl> <path> [--login user pass]
 */
const argv = process.argv.slice(2)
const loginIndex = argv.indexOf('--login')
const credentials =
  loginIndex >= 0 ? { username: argv[loginIndex + 1], password: argv[loginIndex + 2] } : null
const positional = []
for (let i = 0; i < argv.length; i += 1) {
  if (argv[i] === '--login') {
    i += 2
    continue
  }
  positional.push(argv[i])
}
const [baseUrl, targetPath = '/'] = positional
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const version = await (await fetch('http://127.0.0.1:9222/json/version')).json()
const ws = new WebSocket(version.webSocketDebuggerUrl)
let id = 0
const pending = new Map()
const listeners = new Map()
ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id != null) {
    const entry = pending.get(msg.id)
    if (entry) {
      pending.delete(msg.id)
      msg.error ? entry.reject(new Error(JSON.stringify(msg.error))) : entry.resolve(msg.result)
    }
    return
  }
  for (const handler of listeners.get(msg.method) ?? []) handler(msg.params)
})
await new Promise((resolve) => ws.addEventListener('open', resolve))
const send = (method, params = {}, sessionId) => {
  const nid = ++id
  ws.send(JSON.stringify({ id: nid, method, params, sessionId }))
  return new Promise((resolve, reject) => pending.set(nid, { resolve, reject }))
}
const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
await send('Page.enable', {}, sessionId)
await send('Runtime.enable', {}, sessionId)

async function goto(url) {
  const loaded = new Promise((resolve) => {
    const handler = () => {
      listeners.set('Page.loadEventFired', (listeners.get('Page.loadEventFired') ?? []).filter((h) => h !== handler))
      resolve()
    }
    listeners.set('Page.loadEventFired', [...(listeners.get('Page.loadEventFired') ?? []), handler])
  })
  await send('Page.navigate', { url }, sessionId)
  await loaded
  await sleep(1600)
}
const evaluate = async (expression) => {
  const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, sessionId)
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text)
  return result.result.value
}

await goto(baseUrl)
if (credentials) {
  const outcome = await evaluate(`(async () => {
    const res = await fetch('${baseUrl.replace(/\/$/, '')}/api/v1/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
      body: JSON.stringify(${JSON.stringify(credentials)}),
    })
    return res.status
  })()`)
  console.log('[login]', outcome)
}
await goto(`${baseUrl.replace(/\/$/, '')}${targetPath}`)
const report = await evaluate(`(async () => {
  const feed = document.head.querySelector('link[rel="alternate"][type="application/rss+xml"]')
  return {
    title: document.title,
    feed: feed ? feed.getAttribute('href') : null,
    canonical: (document.head.querySelector('link[rel="canonical"]') || {}).href ?? null,
    ogTitle: (document.head.querySelector('meta[property="og:title"]') || {}).content ?? null,
    jsonLd: document.head.querySelectorAll('script[type="application/ld+json"]').length,
    robots: (document.head.querySelector('meta[name="robots"]') || {}).content ?? null,
    description: (document.head.querySelector('meta[name="description"]') || {}).content ?? null,
  }
})()`)
console.log(JSON.stringify(report, null, 2))
await send('Target.closeTarget', { targetId })
process.exit(0)
