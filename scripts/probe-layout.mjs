/**
 * Layout probe: prints bounding boxes and computed spacing for a set of
 * selectors, so oversized gaps can be traced to the element that causes them.
 *
 * Usage: node probe-layout.mjs <baseUrl> <path> [selectors...] [--login user pass] [--mobile]
 */
const CDP = 'http://127.0.0.1:9222'
const argv = process.argv.slice(2)
const base = argv.shift()
const mobile = argv.includes('--mobile')
const loginIndex = argv.indexOf('--login')
let creds = null
if (loginIndex >= 0) {
  creds = { username: argv[loginIndex + 1], password: argv[loginIndex + 2] }
  argv.splice(loginIndex, 3)
}
const rest = argv.filter((a) => a !== '--mobile')
const path = rest.shift() ?? '/'
const selectors = rest.length
  ? rest
  : ['.site-nav', 'main', 'section', 'footer']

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
await send('Emulation.setDeviceMetricsOverride', {
  width: mobile ? 390 : 1440,
  height: mobile ? 844 : 900,
  deviceScaleFactor: 2,
  mobile,
})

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

await send('Page.navigate', { url: `${base}${path}` })
await sleep(2200)

const collect = `(() => {
  const out = { viewport: { w: innerWidth, h: innerHeight }, docHeight: document.documentElement.scrollHeight, nodes: [] };
  for (const sel of ${JSON.stringify(selectors)}) {
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (!r.height) continue;
      const cs = getComputedStyle(el);
      out.nodes.push({
        sel,
        cls: String(el.className || '').slice(0, 60),
        top: Math.round(r.top + scrollY),
        bottom: Math.round(r.bottom + scrollY),
        height: Math.round(r.height),
        marginTop: cs.marginTop,
        marginBottom: cs.marginBottom,
        paddingTop: cs.paddingTop,
        paddingBottom: cs.paddingBottom,
      });
    }
  }
  return out;
})()`

const data = await evaluate(collect)
console.log(JSON.stringify(data, null, 2))
await send('Page.close').catch(() => {})
ws.close()
