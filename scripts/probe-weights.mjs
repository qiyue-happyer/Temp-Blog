/**
 * 统计页面实际渲染出来的字重集合（只算可见文本节点的父元素），
 * 用于核对计划书 6.3「单页最多两个字重」。
 *
 * 用法：node probe-weights.mjs <baseUrl> <path...> [--login user pass]
 */
const CDP = 'http://127.0.0.1:9222'
const args = process.argv.slice(2)
const base = args.shift()
const loginIndex = args.indexOf('--login')
let creds = null
if (loginIndex >= 0) {
  creds = { username: args[loginIndex + 1], password: args[loginIndex + 2] }
  args.splice(loginIndex, 3)
}
const paths = args.length ? args : ['/']

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function rpc(ws, id, method, params = {}) {
  return new Promise((resolve, reject) => {
    const onMessage = (event) => {
      const msg = JSON.parse(event.data)
      if (msg.id === id) {
        ws.removeEventListener('message', onMessage)
        msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result)
      }
    }
    ws.addEventListener('message', onMessage)
    ws.send(JSON.stringify({ id, method, params }))
  })
}

const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: 'PUT' })).json()
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((r) => ws.addEventListener('open', r, { once: true }))
let seq = 0
const send = (m, p) => rpc(ws, ++seq, m, p)
const evaluate = async (expression) => {
  const res = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.exception?.description)
  return res.result.value
}

await send('Page.enable')
await send('Runtime.enable')

const collect = `(() => {
  const seen = {}
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  const node = walker.currentNode
  let n
  while ((n = walker.nextNode())) {
    const text = n.textContent.trim()
    if (!text) continue
    const el = n.parentElement
    if (!el || el.closest('svg')) continue
    const rect = el.getBoundingClientRect()
    if (rect.width < 2 || rect.height < 2) continue
    const style = getComputedStyle(el)
    if (style.visibility === 'hidden' || style.display === 'none' || parseFloat(style.opacity) === 0) continue
    const w = style.fontWeight
    seen[w] = (seen[w] || 0) + 1
  }
  return seen
})()`

if (creds) {
  await send('Page.navigate', { url: `${base}/login` })
  await sleep(1500)
  await evaluate(`(async () => {
    const res = await fetch('${base}/api/v1/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
      body: JSON.stringify(${JSON.stringify(creds)}),
    })
    localStorage.setItem('purin.auth.hint', '1')
    return res.status
  })()`)
}

const failures = []
for (const path of paths) {
  await send('Page.navigate', { url: `${base}${path}` })
  await sleep(1800)
  const weights = await evaluate(collect)
  const keys = Object.keys(weights).sort()
  const ok = keys.length <= 2
  console.log(`${ok ? 'ok  ' : 'WARN'} ${path.padEnd(24)} weights=${keys.join(',')} ${JSON.stringify(weights)}`)
  if (!ok) failures.push(path)
}

await send('Page.close').catch(() => {})
ws.close()
console.log(failures.length ? `\n${failures.length} page(s) exceed two weights` : '\nall pages within two weights')
process.exit(0)
