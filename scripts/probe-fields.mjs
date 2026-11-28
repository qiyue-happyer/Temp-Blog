/**
 * probe-fields.mjs — 表单控件可见性探针
 *
 * 背景：浅色主题下 `.admin-panel` / `.card` 是纯白 `#ffffff`，输入框曾经也用
 * `--c-bg`（同样纯白），两者只靠 `--c-hairline`（8% 黑）一条描边区分，实际
 * 屏幕上看不出输入框在哪。最终方案是**白底 + 深描边**（`--c-field-border`
 * 55% 黑），所以判定标准是「边框够不够看得见」，不是「底色和面板不一样」。
 *
 * 判据（WCAG 相对亮度对比度）：
 *   - 描边 vs 面板底色 >= 3.0（非文字图形元素的 1.4.11 门槛）
 *   - 描边宽度不是 0
 *   - 控件文字 vs 控件底色 >= 4.5（AA 正文）
 *
 * 登录页和搜索页必须在登录**之前**测：登录后再去 /login 会被重定向进后台。
 *
 * 用法：
 *   node scripts/probe-fields.mjs <baseUrl> [--login user pass]
 */

const CDP_URL = 'http://127.0.0.1:9222'

const args = process.argv.slice(2)
const baseUrl = args[0] ?? 'http://127.0.0.1:8000'
const loginIndex = args.indexOf('--login')
const credentials =
  loginIndex >= 0 ? { username: args[loginIndex + 1], password: args[loginIndex + 2] } : null

const ANON_PAGES = [
  { path: '/login', label: '登录页' },
  { path: '/search', label: '搜索页' },
]
const ADMIN_PAGES = [
  { path: '/admin/posts/new', label: '写文章' },
  { path: '/admin/settings', label: '设置' },
]

const MIN_BORDER_CONTRAST = 3.0
const MIN_INK_CONTRAST = 4.5

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const FAILS = []
function check(label, ok, detail) {
  const suffix = detail === undefined ? '' : ` — ${JSON.stringify(detail)}`
  if (ok) console.log(`  ok   ${label}${suffix}`)
  else {
    console.log(`  FAIL ${label}${suffix}`)
    FAILS.push(label)
  }
}

/** 注入页面的测量函数：返回每个控件的边框/文字对比度。 */
const MEASURE = `JSON.stringify((() => {
  const parse = (value) => {
    const parts = (value.match(/[\\d.]+/g) || []).map(Number)
    if (parts.length < 3) return null
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 }
  }
  const composite = (fg, bg) => ({
    r: Math.round(fg.r * fg.a + bg.r * (1 - fg.a)),
    g: Math.round(fg.g * fg.a + bg.g * (1 - fg.a)),
    b: Math.round(fg.b * fg.a + bg.b * (1 - fg.a)),
    a: 1,
  })
  const luminance = (c) => {
    const channel = (v) => {
      const s = v / 255
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b)
  }
  const ratio = (a, b) => {
    const la = Math.max(luminance(a), luminance(b))
    const lb = Math.min(luminance(a), luminance(b))
    return Number(((la + 0.05) / (lb + 0.05)).toFixed(3))
  }
  // 控件背后第一个不透明底色即「面板」基线
  const panelOf = (el) => {
    let node = el.parentElement
    while (node) {
      const c = parse(getComputedStyle(node).backgroundColor)
      if (c && c.a >= 0.99) return c
      node = node.parentElement
    }
    return { r: 255, g: 255, b: 255, a: 1 }
  }

  const selectors = ['.input', '.textarea', 'button.select', '.search-box__input']
  const fields = []
  for (const selector of selectors) {
    for (const el of document.querySelectorAll(selector)) {
      const rect = el.getBoundingClientRect()
      if (rect.width < 1 || rect.height < 1) continue
      const cs = getComputedStyle(el)
      const panel = panelOf(el)
      const bg = composite(parse(cs.backgroundColor), panel)
      const border = composite(parse(cs.borderTopColor), panel)
      fields.push({
        selector,
        borderVsPanel: ratio(border, panel),
        borderVsBg: ratio(border, bg),
        inkVsBg: ratio(parse(cs.color), bg),
        borderWidth: cs.borderTopWidth,
        bg: 'rgb(' + bg.r + ',' + bg.g + ',' + bg.b + ')',
        panel: 'rgb(' + panel.r + ',' + panel.g + ',' + panel.b + ')',
      })
    }
  }
  return { fields }
})())`

const target = await (await fetch(`${CDP_URL}/json/new?${encodeURIComponent(baseUrl + '/login')}`, { method: 'PUT' })).json()
const socket = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((resolve) => socket.addEventListener('open', resolve, { once: true }))

let sequence = 0
const call = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const id = ++sequence
    const handler = (event) => {
      const payload = JSON.parse(event.data)
      if (payload.id !== id) return
      socket.removeEventListener('message', handler)
      if (payload.error) reject(new Error(payload.error.message))
      else resolve(payload.result)
    }
    socket.addEventListener('message', handler)
    socket.send(JSON.stringify({ id, method, params }))
  })

const evaluate = async (expression, awaitPromise = false) => {
  const result = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise })
  return result.result.value
}

async function measurePage(theme, page) {
  await call('Page.navigate', { url: baseUrl + page.path })
  await sleep(page.path.startsWith('/admin') ? 2200 : 1500)
  await evaluate(`document.documentElement.setAttribute('data-theme', ${JSON.stringify(theme)})`)
  await sleep(250)
  const report = JSON.parse(await evaluate(MEASURE))
  if (!report.fields.length) {
    const diagnostic = JSON.parse(
      await evaluate(`JSON.stringify({
        path: location.pathname,
        inputs: document.querySelectorAll('.input').length,
        boxes: [...document.querySelectorAll('.input')].map((el) => {
          const r = el.getBoundingClientRect()
          return { w: Math.round(r.width), h: Math.round(r.height) }
        }),
      })`),
    )
    check(`${theme}/${page.label} 有可测量的表单控件`, false, diagnostic)
    return
  }
  const weakest = report.fields.reduce((a, b) => (b.borderVsPanel < a.borderVsPanel ? b : a))
  const dullest = report.fields.reduce((a, b) => (b.inkVsBg < a.inkVsBg ? b : a))
  check(
    `${theme}/${page.label} 控件描边可见 (${report.fields.length} 个)`,
    weakest.borderVsPanel >= MIN_BORDER_CONTRAST && weakest.borderWidth !== '0px',
    { borderVsPanel: weakest.borderVsPanel, borderWidth: weakest.borderWidth },
  )
  check(`${theme}/${page.label} 控件文字达 AA`, dullest.inkVsBg >= MIN_INK_CONTRAST, {
    inkVsBg: dullest.inkVsBg,
  })
}

await call('Page.enable')
await call('Network.enable')
await call('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false })

// ---- 匿名阶段：登录页必须此时测，登录后再访问会被重定向 ----
await call('Network.clearBrowserCookies')
await sleep(300)
for (const theme of ['light', 'dark']) {
  for (const page of ANON_PAGES) await measurePage(theme, page)
}

// ---- 登录后阶段 ----
if (credentials) {
  await call('Page.navigate', { url: `${baseUrl}/login` })
  await sleep(1500)
  const status = await evaluate(
    `(async () => {
      const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(${JSON.stringify(credentials)}),
      })
      return response.status
    })()`,
    true,
  )
  check('登录成功', status === 200, { status })
  for (const theme of ['light', 'dark']) {
    for (const page of ADMIN_PAGES) await measurePage(theme, page)
  }
}

await call('Page.navigate', { url: 'about:blank' })
socket.close()

if (FAILS.length) {
  console.log(`\n${FAILS.length} FAILED`)
  process.exit(1)
}
console.log('\nALL OK')
process.exit(0)
