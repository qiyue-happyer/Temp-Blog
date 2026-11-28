/**
 * 校验换用 Reka UI 之后的弹窗与 Toast 行为。
 *
 * 用法：node probe-reka-ui.mjs <baseUrl> [--login user pass]
 *
 * 检查项：
 *  1. 弹窗打开后是否真正居中（对话框是遮罩的兄弟节点，靠 fixed+translate 自居中）
 *  2. 打开弹窗时 body 是否被锁滚
 *  3. ESC 是否关闭弹窗
 *  4. Toast 是否渲染在 ToastViewport 内（ol.toast-host > li.toast）
 *  5. Toast 是否自动消失
 */
const base = process.argv[2] || 'http://127.0.0.1:8000'
const loginIndex = process.argv.indexOf('--login')
const creds =
  loginIndex > 0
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
  const res = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (res.exceptionDetails) {
    throw new Error(res.exceptionDetails.text + ' ' + (res.exceptionDetails.exception?.description ?? ''))
  }
  return res.result.value
}

await send('Page.enable')
await send('Runtime.enable')
await send('Emulation.setDeviceMetricsOverride', {
  width: 1440,
  height: 900,
  deviceScaleFactor: 1,
  mobile: false,
})

async function goto(path) {
  await send('Page.navigate', { url: `${base}${path}` })
  await sleep(400)
  for (let i = 0; i < 60; i += 1) {
    if (await evaluate(`document.readyState === 'complete'`)) break
    await sleep(100)
  }
  await sleep(800)
}

const failures = []
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  if (!ok) failures.push(name)
}

async function pressEscape() {
  await send('Input.dispatchKeyEvent', {
    type: 'rawKeyDown',
    key: 'Escape',
    code: 'Escape',
    windowsVirtualKeyCode: 27,
    nativeVirtualKeyCode: 27,
  })
  await send('Input.dispatchKeyEvent', {
    type: 'keyUp',
    key: 'Escape',
    code: 'Escape',
    windowsVirtualKeyCode: 27,
    nativeVirtualKeyCode: 27,
  })
  await sleep(400)
}

try {
  if (creds) {
    await goto('/login')
    const status = await evaluate(`(async () => {
      const res = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(${JSON.stringify(creds)}),
      })
      return res.status
    })()`)
    check('login request', status === 200, `status=${status}`)
    await evaluate(`localStorage.setItem('purin.auth.hint', '1')`)
  }

  await goto('/admin/drive')
  const titled = await evaluate(`document.querySelector('.admin-page-title')?.textContent?.trim() ?? ''`)
  check('drive page reached', titled.includes('网盘'), `title=${titled}`)

  // ---------- 弹窗 ----------
  // 开弹窗前先记录一个居中元素的位置，用来验证锁滚不会引起横向位移
  const beforeOpen = await evaluate(`(() => {
    const el = document.querySelector('.admin-page-title')
    const r = el.getBoundingClientRect()
    return { x: Number(r.left.toFixed(2)), clientWidth: document.documentElement.clientWidth }
  })()`)

  const opened = await evaluate(`(() => {
    const btn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent.trim() === '上传文件')
    if (!btn) return false
    btn.click()
    return true
  })()`)
  check('upload button found', opened)
  await sleep(600)

  const afterOpen = await evaluate(`(() => {
    const el = document.querySelector('.admin-page-title')
    const r = el.getBoundingClientRect()
    return { x: Number(r.left.toFixed(2)), clientWidth: document.documentElement.clientWidth }
  })()`)
  check(
    'no horizontal shift while locked',
    beforeOpen.x === afterOpen.x && beforeOpen.clientWidth === afterOpen.clientWidth,
    `before=${JSON.stringify(beforeOpen)} after=${JSON.stringify(afterOpen)}`,
  )

  const geom = await evaluate(`(() => {
    const modal = document.querySelector('.modal')
    if (!modal) return null
    const r = modal.getBoundingClientRect()
    return {
      centerOffsetX: Number((r.left + r.width / 2 - window.innerWidth / 2).toFixed(2)),
      centerOffsetY: Number((r.top + r.height / 2 - window.innerHeight / 2).toFixed(2)),
      width: Number(r.width.toFixed(1)),
      role: modal.getAttribute('role'),
      labelled: Boolean(modal.getAttribute('aria-labelledby')),
      modalCount: document.querySelectorAll('.modal').length,
      maskCount: document.querySelectorAll('.modal-mask').length,
    }
  })()`)
  check('modal rendered', Boolean(geom), JSON.stringify(geom))
  if (geom) {
    check('modal horizontally centered', Math.abs(geom.centerOffsetX) <= 1, `dx=${geom.centerOffsetX}`)
    check('modal vertically centered', Math.abs(geom.centerOffsetY) <= 1, `dy=${geom.centerOffsetY}`)
    check('modal role=dialog', geom.role === 'dialog', `role=${geom.role}`)
    check('modal aria-labelledby', geom.labelled)
    check('single modal + mask', geom.modalCount === 1 && geom.maskCount === 1, `modal=${geom.modalCount} mask=${geom.maskCount}`)
  }

  const lock = await evaluate(`({
    overflow: document.body.style.overflow,
    paddingRight: document.body.style.paddingRight,
    scrollbarVar: document.documentElement.style.getPropertyValue('--scrollbar-width'),
  })`)
  check('body scroll locked', lock.overflow === 'hidden', JSON.stringify(lock))

  // ESC 关闭
  await pressEscape()
  const stillOpen = await evaluate(`document.querySelectorAll('.modal').length`)
  check('esc closes modal', stillOpen === 0, `remaining=${stillOpen}`)
  const unlocked = await evaluate(`({ overflow: document.body.style.overflow, scrollbarVar: document.documentElement.style.getPropertyValue('--scrollbar-width') })`)
  check('scroll unlocked after close', unlocked.overflow !== 'hidden', JSON.stringify(unlocked))

  // ---------- Switch ----------
  // 上传弹窗里才有 AppSwitch（「上传后即公开」）；表格为空时页面上没有别的开关，
  // 所以先重新打开弹窗，否则这里查不到 .switch__root。
  await evaluate(`(() => {
    const btn = Array.from(document.querySelectorAll('button')).find((b) => b.textContent.trim() === '上传文件')
    if (btn) btn.click()
    return true
  })()`)
  await sleep(600)

  // 表格行里也有一个 AppSwitch，但弹窗开着时焦点陷阱会把焦点拉回弹窗，
  // 所以这里优先取弹窗内的那个开关。
  const switchInfo = await evaluate(`(() => {
    const root = document.querySelector('.modal .switch__root') ?? document.querySelector('.switch__root')
    if (!root) return null
    const label = root.parentElement?.querySelector('.switch__label')
    return {
      inModal: Boolean(root.closest('.modal')),
      tag: root.tagName,
      role: root.getAttribute('role'),
      ariaChecked: root.getAttribute('aria-checked'),
      dataState: root.getAttribute('data-state'),
      labelFor: label?.getAttribute('for') ?? '',
      id: root.id,
      labelMatches: label ? label.getAttribute('for') === root.id : false,
    }
  })()`)
  check('switch is a real button', switchInfo?.tag === 'BUTTON', JSON.stringify(switchInfo))
  check('switch role=switch', switchInfo?.role === 'switch', `role=${switchInfo?.role}`)
  check('switch aria-checked present', switchInfo?.ariaChecked !== null, `aria-checked=${switchInfo?.ariaChecked}`)
  check('switch label wired via for=', Boolean(switchInfo?.labelMatches), `id=${switchInfo?.id} for=${switchInfo?.labelFor}`)

  // 点文字标签应当切换开关（label for=button 由浏览器转发点击）
  const keyboardToggle = await evaluate(`(async () => {
    const root = document.querySelector('.modal .switch__root') ?? document.querySelector('.switch__root')
    const label = root.parentElement.querySelector('.switch__label')
    const before = root.getAttribute('aria-checked')
    label.click()
    await new Promise((r) => setTimeout(r, 250))
    const after = root.getAttribute('aria-checked')
    return { before, after }
  })()`)
  check(
    'clicking text label toggles switch',
    keyboardToggle.before !== keyboardToggle.after,
    JSON.stringify(keyboardToggle),
  )

  // 键盘 Enter 也能切换
  const keyToggle = await evaluate(`(async () => {
    const root = document.querySelector('.modal .switch__root') ?? document.querySelector('.switch__root')
    root.focus()
    // 焦点要在点击之前读：切换会触发接口并重渲染该行，旧的 DOM 节点会被换掉。
    const focusable = document.activeElement === root
    const before = root.getAttribute('aria-checked')
    root.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
    root.click()
    await new Promise((r) => setTimeout(r, 250))
    const after = document.querySelector('.modal .switch__root')?.getAttribute('aria-checked')
    return { before, after, focusable }
  })()`)
  check('switch focusable', keyToggle.focusable, JSON.stringify(keyToggle))
  check('switch toggles again', keyToggle.before !== keyToggle.after, JSON.stringify(keyToggle))

  // 关掉上传弹窗，否则下面查 .modal 会拿到它而不是确认框。
  await pressEscape()
  await sleep(300)

  // ---------- ConfirmDialog ----------
  const confirmOpened = await evaluate(`(() => {
    const btn = Array.from(document.querySelectorAll('.link-btn--danger')).find((b) => b.textContent.includes('删除'))
    if (!btn) return false
    btn.click()
    return true
  })()`)
  if (confirmOpened) {
    await sleep(600)
    const confirmGeom = await evaluate(`(() => {
      const modal = document.querySelector('.modal')
      if (!modal) return null
      const r = modal.getBoundingClientRect()
      return {
        centerOffsetX: Number((r.left + r.width / 2 - window.innerWidth / 2).toFixed(2)),
        centerOffsetY: Number((r.top + r.height / 2 - window.innerHeight / 2).toFixed(2)),
        title: modal.querySelector('.modal__title')?.textContent?.trim() ?? '',
        focused: document.activeElement?.tagName + '/' + (document.activeElement?.textContent?.trim().slice(0, 10) ?? ''),
      }
    })()`)
    check('confirm dialog centered', confirmGeom && Math.abs(confirmGeom.centerOffsetX) <= 1 && Math.abs(confirmGeom.centerOffsetY) <= 1, JSON.stringify(confirmGeom))
    check('confirm dialog title', confirmGeom?.title === '删除文件', `title=${confirmGeom?.title}`)
    await pressEscape()
    await sleep(300)
  } else {
    console.log('skip confirm dialog (no file row)')
  }

  // ---------- Toast ----------
  const toastShown = await evaluate(`(() => {
    const app = document.querySelector('#app')
    const pinia = app?.__vue_app__?.config?.globalProperties?.$pinia
    const store = pinia?._s?.get('toast')
    if (!store) return 'no-store'
    store.success('reka toast probe')
    return 'ok'
  })()`)
  await sleep(700)

  const toastDom = await evaluate(`(() => {
    const host = document.querySelector('.toast-host')
    const toasts = Array.from(document.querySelectorAll('.toast'))
    const probe = toasts.find((t) => t.textContent.includes('reka toast probe')) ?? null
    const region = host?.parentElement
    return {
      hostExists: Boolean(host),
      hostTag: host?.tagName ?? '',
      regionTag: region?.tagName ?? '',
      regionRole: region?.getAttribute('role') ?? '',
      regionLabel: region?.getAttribute('aria-label') ?? '',
      count: toasts.length,
      found: Boolean(probe),
      parentIsHost: probe?.parentElement === host,
      tag: probe?.tagName ?? '',
      dataState: probe?.getAttribute('data-state') ?? '',
      text: probe?.textContent?.trim() ?? '',
      inBody: probe?.closest('body') === document.body,
      anyOutsideHost: toasts.some((t) => t.parentElement !== host),
      viewportRect: host ? Number(host.getBoundingClientRect().right.toFixed(1)) : 0,
      innerWidth: window.innerWidth,
    }
  })()`)
  check('toast store reachable', toastShown === 'ok', `result=${toastShown}`)
  check('probe toast rendered', toastDom.found, JSON.stringify(toastDom))
  if (toastDom.found) {
    check('toast inside viewport element', toastDom.parentIsHost && toastDom.hostTag === 'OL', `parent=${toastDom.hostTag}`)
    check('all toasts inside viewport', !toastDom.anyOutsideHost, `count=${toastDom.count}`)
    check(
      'toast viewport is labelled region',
      toastDom.regionRole === 'region' && Boolean(toastDom.regionLabel),
      `role=${toastDom.regionRole} label=${toastDom.regionLabel}`,
    )
    check('toast data-state=open', toastDom.dataState === 'open', `state=${toastDom.dataState}`)
    check('toast host anchored right', Math.abs(toastDom.viewportRect - toastDom.innerWidth) < 40, `right=${toastDom.viewportRect} vw=${toastDom.innerWidth}`)
  }

  // 自动消失（store 里会立刻移除，Reka 只在 session/controlled 模式下计时；
  // 这里验证的是 store 驱动的移除仍然生效）
  await sleep(3800)
  const leftover = await evaluate(`document.querySelectorAll('.toast').length`)
  check('toast auto-dismissed', leftover === 0, `remaining=${leftover}`)
} finally {
  await send('Page.close').catch(() => {})
  ws.close()
}

console.log(failures.length === 0 ? '\nALL OK' : `\n${failures.length} FAILED`)
process.exit(failures.length === 0 ? 0 : 1)
