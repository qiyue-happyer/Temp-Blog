/**
 * 文章页版心探针：目录靠左、正文够宽、两者与封面左对齐。
 *
 * 回归背景：`.post-layout` 曾经只写 `max-width + margin:0 auto`，没有显式宽度。
 * 它的父级 `.post-view` 是纵向 flex，而 auto margin 的优先级高于 stretch，
 * 于是这个 grid 在交叉轴上按 max-content 收缩 —— 目录 220px + 正文只剩 326px，
 * 页面中间那点内容被两侧的大留白夹着，看起来像没做完。改成 `width:100%` 后
 * 正文回到 836px。这条探针就是为了让那个 bug 无法悄悄回来。
 *
 * 用法：node scripts/probe-post.mjs <baseUrl> [slug]
 */
const CDP = 'http://127.0.0.1:9222'
const base = process.argv[2] ?? 'http://127.0.0.1:8000'
const slug = process.argv[3] ?? '写在开始之前'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: 'PUT' })).json()
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((r) => ws.addEventListener('open', r, { once: true }))
let seq = 0
function rpc(method, params = {}) {
  const id = ++seq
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
async function evaluate(expression) {
  const res = await rpc('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text)
  return res.result.value
}
await rpc('Page.enable')
await rpc('Network.enable')
await rpc('Network.setCacheDisabled', { cacheDisabled: true })

const results = []
function check(name, ok, detail = '') {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  results.push(ok)
}

const SNAPSHOT = `(() => {
  const box = (el) => {
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { x: Math.round(r.x), w: Math.round(r.width), right: Math.round(r.right) }
  }
  const layout = document.querySelector('.post-layout')
  const toc = document.querySelector('.toc')
  const main = document.querySelector('.post-main')
  const cover = document.querySelector('.post-cover, .post-cover-ph')
  const head = document.querySelector('.post-head')
  const para = document.querySelector('.post-main p')
  const style = layout ? getComputedStyle(layout) : null
  return {
    path: location.pathname,
    missing: !layout,
    layout: box(layout),
    cols: style ? style.gridTemplateColumns : null,
    gap: style ? style.gap : null,
    toc: box(toc),
    tocDisplay: toc ? getComputedStyle(toc).display : null,
    main: box(main),
    cover: box(cover),
    head: box(head),
    para: box(para),
    viewport: window.innerWidth,
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  }
})()`

async function measure(width) {
  await rpc('Emulation.setDeviceMetricsOverride', {
    width,
    height: 900,
    deviceScaleFactor: 1,
    mobile: width < 700,
  })
  await rpc('Page.navigate', { url: `${base}/posts/${encodeURIComponent(slug)}` })
  await sleep(width === 1440 ? 2600 : 1600)
  return evaluate(SNAPSHOT)
}

const wide = await measure(1440)
console.log(`\n[桌面 1440]\n${JSON.stringify(wide)}`)

check('post page renders the two-column layout', wide.missing === false && wide.layout !== null)
check(
  'body column is wide enough to read comfortably',
  wide.main.w >= 780,
  `main=${wide.main.w}px (目标 ≥780)`,
)
check(
  'the table of contents sits in a narrow left rail',
  wide.toc.w > 0 && wide.toc.w <= 240,
  `toc=${wide.toc.w}px`,
)
check(
  'the rail is left of the body and they do not overlap',
  wide.toc.right <= wide.main.x,
  `tocRight=${wide.toc.right} mainX=${wide.main.x} gap=${wide.gap}`,
)
check(
  'the layout spans the shell instead of shrinking to max-content',
  wide.layout.w >= wide.main.w + wide.toc.w + 40,
  `layout=${wide.layout.w} toc+main=${wide.toc.w + wide.main.w}`,
)
check(
  'title, cover and body share the same left edge',
  wide.head.x === wide.layout.x && wide.cover.x === wide.layout.x && wide.main.w > 0,
  `head=${wide.head.x} cover=${wide.cover.x} layout=${wide.layout.x}`,
)
check(
  'paragraphs fill the body column',
  wide.para.w >= wide.main.w - 24,
  `p=${wide.para.w} main=${wide.main.w}`,
)
check('no horizontal overflow on desktop', wide.overflow <= 0, `overflow=${wide.overflow}`)

const narrow = await measure(390)
console.log(`\n[手机 390]\n${JSON.stringify(narrow)}`)
check('the rail folds away on phones', narrow.tocDisplay === 'none', `display=${narrow.tocDisplay}`)
check(
  'the body takes the whole narrow column',
  narrow.main.w >= 300 && narrow.main.w <= 390,
  `main=${narrow.main.w}px`,
)
check('no horizontal overflow on phones', narrow.overflow <= 0, `overflow=${narrow.overflow}`)

ws.close()
await fetch(`${CDP}/json/close/${target.id}`).catch(() => {})

const failed = results.filter((ok) => !ok).length
console.log(failed === 0 ? '\nALL OK' : `\n${failed} check(s) FAILED`)
process.exit(failed === 0 ? 0 : 1)
