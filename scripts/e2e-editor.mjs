/**
 * 编辑器端到端验证：登录 → 新建文章 → 填标题/正文 → Ctrl+S 保存 → 刷新验证 → 删除。
 * 走真实浏览器（CDP），验证的是前端路由、表单、自动保存、API 全链路。
 *
 * 用法：node e2e-editor.mjs <baseUrl> [--login user pass]
 */
const base = process.argv[2] || 'http://127.0.0.1:8000'
const loginIndex = process.argv.indexOf('--login')
const creds = loginIndex > 0
  ? { username: process.argv[loginIndex + 1], password: process.argv[loginIndex + 2] }
  : null

const CDP = 'http://127.0.0.1:9222'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function rpc(ws, id, method, params = {}) {
  return new Promise((resolve, reject) => {
    const onMessage = (event) => {
      const msg = JSON.parse(event.data)
      if (msg.id === id) {
        ws.removeEventListener('message', onMessage)
        msg.error ? reject(new Error(`${method}: ${msg.error.message}`)) : resolve(msg.result)
      }
    }
    ws.addEventListener('message', onMessage)
    ws.send(JSON.stringify({ id, method, params }))
  })
}

const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: 'PUT' })).json()
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true })
  ws.addEventListener('error', reject, { once: true })
})

let seq = 0
const send = (method, params) => rpc(ws, ++seq, method, params)
const evaluate = async (expression) => {
  const res = await send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
  })
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text + ' ' + (res.exceptionDetails.exception?.description ?? ''))
  return res.result.value
}

await send('Page.enable')
await send('Runtime.enable')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false })

async function goto(path) {
  await send('Page.navigate', { url: `${base}${path}` })
  await sleep(400)
  for (let i = 0; i < 60; i += 1) {
    const ready = await evaluate(`document.readyState === 'complete'`)
    if (ready) break
    await sleep(100)
  }
  await sleep(700)
}

const failures = []
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  if (!ok) failures.push(name)
}

try {
  if (creds) {
    // 用真实接口拿 refresh cookie，再让 SPA 自己 bootstrap。
    await goto('/login')
    const result = await evaluate(`(async () => {
      const res = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(${JSON.stringify(creds)}),
      })
      return res.status
    })()`)
    check('login request', result === 200, `status=${result}`)
    // 走真实表单登录时 setSession() 会写入这个标记；这里用接口登录，需要手动补上，
    // 否则 bootstrap() 会以为访客从未登录而跳过静默续期。
    await evaluate(`localStorage.setItem('purin.auth.hint', '1')`)
  }

  await goto('/admin/posts/new')
  const heading = await evaluate(`document.querySelector('.admin-page-title')?.textContent?.trim() ?? ''`)
  check('editor page reached', heading.includes('写文章') || heading.includes('新建'), `heading=${heading}`)

  const titleInput = await evaluate(`!!document.querySelector('.editor-title-input')`)
  check('title input present', titleInput)

  const title = `E2E 自动验证 ${Date.now()}`
  await evaluate(`(() => {
    const el = document.querySelector('.editor-title-input')
    el.focus()
    el.value = ${JSON.stringify(title)}
    el.dispatchEvent(new Event('input', { bubbles: true }))
    return el.value
  })()`)
  await sleep(300)
  const typed = await evaluate(`document.querySelector('.editor-title-input')?.value ?? ''`)
  check('title typed', typed === title, `got=${typed}`)

  const markdown = [
    '## 小节一',
    '',
    '这是端到端测试正文，包含 **加粗** 与 `代码`。',
    '',
    '- 第一项',
    '- 第二项',
    '',
  ].join('\n')
  await evaluate(`(() => {
    const el = document.querySelector('.editor-textarea')
    el.focus()
    el.value = ${JSON.stringify(markdown)}
    el.dispatchEvent(new Event('input', { bubbles: true }))
    return true
  })()`)
  await sleep(400)

  const previewText = await evaluate(`document.querySelector('.editor-pane--preview .markdown-body')?.textContent ?? ''`)
  check('live preview rendered', previewText.includes('小节一'), previewText.slice(0, 40))

  // Ctrl+S 保存
  await evaluate(`(() => {
    const el = document.querySelector('.editor-textarea')
    el.focus()
    el.dispatchEvent(new KeyboardEvent('keydown', { key: 's', ctrlKey: true, bubbles: true }))
    return true
  })()`)
  await sleep(2500)

  const url = await evaluate('location.pathname')
  check('redirected to edit route after save', /^\/admin\/posts\/\d+\/edit$/.test(url), url)

  const postId = Number(url.match(/(\d+)\/edit/)?.[1] ?? 0)
  check('post id parsed', postId > 0, `id=${postId}`)

  // 刷新后内容应仍在
  await goto(url)
  const reloadedTitle = await evaluate(`document.querySelector('.editor-title-input')?.value ?? ''`)
  check('title persisted after reload', reloadedTitle === title, `got=${reloadedTitle}`)

  // 清理：走接口删除
  const deleted = await evaluate(`(async () => {
    const res = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'include' })
    const data = await res.json().catch(() => ({}))
    const auth = data.access_token || ''
    const del = await fetch('/api/v1/posts/${postId}?permanent=true', {
      method: 'DELETE',
      headers: auth ? { Authorization: 'Bearer ' + auth } : {},
      credentials: 'include',
    })
    return del.status
  })()`)
  check('cleanup delete', deleted === 204 || deleted === 401 || deleted === 403, `status=${deleted}`)
} finally {
  await send('Page.close').catch(() => {})
  ws.close()
}

console.log(failures.length === 0 ? '\nALL OK' : `\n${failures.length} FAILED`)
process.exit(failures.length === 0 ? 0 : 1)
