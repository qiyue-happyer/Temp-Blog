/**
 * Measures whether a page switch shifts horizontally: compares nav geometry
 * across routes while reporting scrollbar presence (innerWidth - clientWidth).
 *
 * Usage: node probe-nav-shift.mjs <baseUrl> <path...>
 */
const CDP = 'http://127.0.0.1:9222'
const argv = process.argv.slice(2)
const base = argv.shift()
const paths = argv.length ? argv : ['/', '/archive', '/tags', '/about', '/links']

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
await rpc(ws, 1, 'Page.enable')
await rpc(ws, 2, 'Emulation.setDeviceMetricsOverride', {
  width: 1440,
  height: 900,
  deviceScaleFactor: 1,
  mobile: false,
})

const probe = `(() => {
  const r = (sel) => {
    const el = document.querySelector(sel)
    if (!el) return null
    const b = el.getBoundingClientRect()
    return { x: Math.round(b.x * 100) / 100, w: Math.round(b.width * 100) / 100 }
  }
  const links = [...document.querySelectorAll('.site-nav__links .site-nav__link')]
  return {
    path: location.pathname,
    innerWidth: window.innerWidth,
    clientWidth: document.documentElement.clientWidth,
    scrollbar: window.innerWidth - document.documentElement.clientWidth,
    scrollHeight: document.documentElement.scrollHeight,
    viewport: window.innerHeight,
    docW: document.documentElement.clientWidth + 'px',
    nav: r('.site-nav'),
    links: r('.site-nav__links'),
    brand: r('.site-nav__brand'),
    firstLink: links.length ? Math.round(links[0].getBoundingClientRect().x * 100) / 100 : null,
    lastName: links.length ? links[links.length - 1].textContent.trim() : null
  }
})()`

console.log('path                 scrollbar  docClientW  navX    navW    linksX  brandX  h/ vh')
const rows = []
for (const p of paths) {
  await rpc(ws, 10, 'Page.navigate', { url: base + p })
  await sleep(1400)
  const res = await rpc(ws, 11, 'Runtime.evaluate', { expression: probe, returnByValue: true })
  const v = res.result.value
  rows.push(v)
  console.log(
    `${v.path.padEnd(20)} ${String(v.scrollbar).padEnd(10)} ${String(v.clientWidth).padEnd(11)} ` +
      `${String(v.nav?.x).padEnd(7)} ${String(v.nav?.w).padEnd(7)} ${String(v.links?.x).padEnd(7)} ` +
      `${String(v.brand?.x).padEnd(7)} ${v.scrollHeight}/${v.viewport}`,
  )
}

const xs = rows.map((r) => r.links?.x).filter((x) => typeof x === 'number')
const spread = xs.length ? Math.max(...xs) - Math.min(...xs) : 0
console.log(`\nlinksX spread across pages: ${Math.round(spread * 100) / 100}px`)
ws.close()
await fetch(`${CDP}/json/close/${target.id}`)

// 退出码让 `npm run probe:nav` 能被脚本/CI 直接判定
if (spread > 0.5) {
  console.log(`FAIL 导航横向位移 ${Math.round(spread * 100) / 100}px（应为 0）`)
  process.exit(1)
}
console.log('ALL OK 导航在所有页面上位置一致')
