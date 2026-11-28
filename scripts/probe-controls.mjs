/**
 * 校验换用 Reka UI 的 Select 与 Checkbox 的行为（后台表单与表格）。
 *
 * 用法：node probe-controls.mjs <baseUrl> [--login user pass]
 *
 * 检查项：
 *  1. 状态下拉是真正的 combobox 按钮（role=combobox + aria-controls），不是原生 select
 *  2. 点开后弹出 listbox，选项数与文案正确，选中后触发值更新、文本回填
 *  3. 键盘：焦点在触发器上，ArrowDown 打开、Esc 关闭
 *  4. 表单 checkbox 是 role=checkbox 的按钮，点击后 aria-checked 翻转
 *  5. 文章表格的全选框能选中/取消所有行选框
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
  await sleep(900)
}

const failures = []
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  if (!ok) failures.push(name)
}

async function pressKey(key, code, keyCode) {
  await send('Input.dispatchKeyEvent', {
    type: 'rawKeyDown',
    key,
    code,
    windowsVirtualKeyCode: keyCode,
    nativeVirtualKeyCode: keyCode,
  })
  await send('Input.dispatchKeyEvent', {
    type: 'keyUp',
    key,
    code,
    windowsVirtualKeyCode: keyCode,
    nativeVirtualKeyCode: keyCode,
  })
  await sleep(350)
}

/** Real mouse click at an element's centre — Reka Select opens on pointerdown. */
async function clickSelector(selector, { index = 0 } = {}) {
  const box = await evaluate(`(() => {
    const el = document.querySelectorAll(${JSON.stringify(selector)})[${index}]
    if (!el) return null
    const r = el.getBoundingClientRect()
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 }
  })()`)
  if (!box) return false
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 })
  await sleep(450)
  return true
}

/** Click the listbox option whose text matches, by its real coordinates. */
async function clickOption(label) {
  const box = await evaluate(`(() => {
    const option = Array.from(document.querySelectorAll('[role="option"]')).find(
      (o) => o.textContent.replace('✓', '').trim() === ${JSON.stringify(label)},
    )
    if (!option) return null
    const r = option.getBoundingClientRect()
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 }
  })()`)
  if (!box) return false
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: box.x, y: box.y, button: 'left', clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: box.x, y: box.y, button: 'left', clickCount: 1 })
  await sleep(500)
  return true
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
  }

  // ---------- 状态下拉 ----------
  await goto('/admin/posts/new')
  const trigger = await evaluate(`(() => {
    const el = document.querySelector('#post-status')
    if (!el) return null
    return {
      tag: el.tagName,
      role: el.getAttribute('role') ?? '',
      text: el.textContent?.trim() ?? '',
      haspopup: el.getAttribute('aria-haspopup') ?? '',
      expanded: el.getAttribute('aria-expanded') ?? '',
      nativeSelects: document.querySelectorAll('select').length,
    }
  })()`)
  check('status select rendered', Boolean(trigger), JSON.stringify(trigger))
  check('status select is a combobox button', trigger?.tag === 'BUTTON' && trigger?.role === 'combobox', JSON.stringify(trigger))
  check('status select exposes aria-expanded', trigger?.expanded === 'false', `expanded=${trigger?.expanded}`)
  check('status select initial label', trigger?.text === '草稿', `text=${trigger?.text}`)
  check('no native select left on the page', trigger?.nativeSelects === 0, `selects=${trigger?.nativeSelects}`)

  // 键盘打开（ArrowDown 是 combobox 的展开键）
  await evaluate(`document.querySelector('#post-status').focus()`)
  await pressKey('ArrowDown', 'ArrowDown', 40)
  const openedByKey = await evaluate(`(() => {
    const list = document.querySelector('[role="listbox"]')
    return {
      open: Boolean(list),
      options: Array.from(document.querySelectorAll('[role="option"]')).map((o) => o.textContent.replace('✓', '').trim()),
      expanded: document.querySelector('#post-status')?.getAttribute('aria-expanded') ?? '',
      controls: document.querySelector('#post-status')?.getAttribute('aria-controls') ?? '',
      listId: list?.id ?? '',
      active: document.querySelector('[role="option"][data-highlighted]')?.textContent?.replace('✓', '').trim() ?? '',
    }
  })()`)
  check('ArrowDown opens the listbox', openedByKey.open, JSON.stringify(openedByKey))
  check('aria-expanded flips to true', openedByKey.expanded === 'true', `expanded=${openedByKey.expanded}`)
  check('aria-controls points at the listbox', openedByKey.controls === openedByKey.listId && Boolean(openedByKey.listId), `controls=${openedByKey.controls} list=${openedByKey.listId}`)
  check(
    'listbox lists the three statuses',
    JSON.stringify(openedByKey.options) === JSON.stringify(['草稿', '定时', '已发布']),
    JSON.stringify(openedByKey.options),
  )
  await pressKey('Escape', 'Escape', 27)
  const closedByEsc = await evaluate(`!document.querySelector('[role="listbox"]')`)
  check('Esc closes the listbox', closedByEsc)

  // 鼠标选择「已发布」（用真实指针事件，Reka 在 pointerdown 上展开）
  await clickSelector('#post-status')
  const openedByMouse = await evaluate(`Boolean(document.querySelector('[role="listbox"]'))`)
  check('pointer click opens the listbox', openedByMouse)
  const picked = await clickOption('已发布')
  const afterPick = await evaluate(`(() => {
    const el = document.querySelector('#post-status')
    return {
      text: el?.textContent?.trim() ?? '',
      expanded: el?.getAttribute('aria-expanded') ?? '',
      listOpen: Boolean(document.querySelector('[role="listbox"]')),
      publishedAtHint: document.querySelector('label[for="post-published-at"]')?.textContent?.trim() ?? '',
    }
  })()`)
  check('option click selected 已发布', picked && afterPick.text === '已发布', JSON.stringify({ picked, afterPick }))
  check('scheduled hint appears after picking 定时-like value', afterPick.publishedAtHint === '发布时间', `hint=${afterPick.publishedAtHint}`)
  check('listbox closed after selection', !afterPick.listOpen, `open=${afterPick.listOpen}`)

  // ---------- 表单 checkbox ----------
  const checkbox = await evaluate(`(() => {
    const box = document.querySelector('.check__box')
    if (!box) return null
    return {
      tag: box.tagName,
      role: box.getAttribute('role') ?? '',
      checked: box.getAttribute('aria-checked') ?? '',
      text: box.closest('.check')?.textContent?.trim() ?? '',
    }
  })()`)
  check('form checkbox rendered', Boolean(checkbox), JSON.stringify(checkbox))
  check('form checkbox is role=checkbox', checkbox?.tag === 'BUTTON' && checkbox?.role === 'checkbox', JSON.stringify(checkbox))
  check('form checkbox starts unchecked', checkbox?.checked === 'false', `aria-checked=${checkbox?.checked}`)
  await evaluate(`document.querySelector('.check__box').click()`)
  await sleep(300)
  const checkboxAfter = await evaluate(`(() => {
    const box = document.querySelector('.check__box')
    return {
      checked: box?.getAttribute('aria-checked') ?? '',
      state: box?.getAttribute('data-state') ?? '',
      indicator: Boolean(box?.querySelector('.check__mark')),
      labelClickable: true,
    }
  })()`)
  check(
    'form checkbox toggles to checked',
    checkboxAfter.checked === 'true' && checkboxAfter.state === 'checked' && checkboxAfter.indicator,
    JSON.stringify(checkboxAfter),
  )
  await evaluate(`document.querySelector('.check__box').click()`)
  await sleep(250)

  // 文字标签也应当能切换（span 自己 emit，不依赖 label for=button 的转发）
  const labelToggle = await evaluate(`(async () => {
    const text = document.querySelector('.check .check__label')
    if (!text) return null
    const before = document.querySelector('.check__box')?.getAttribute('aria-checked') ?? ''
    text.click()
    await new Promise((r) => setTimeout(r, 300))
    const after = document.querySelector('.check__box')?.getAttribute('aria-checked') ?? ''
    return { text: text.textContent.trim(), before, after }
  })()`)
  check(
    'clicking checkbox text toggles it',
    Boolean(labelToggle) && labelToggle.before !== labelToggle.after,
    JSON.stringify(labelToggle),
  )
  await evaluate(`document.querySelector('.check__box').click()`)
  await sleep(250)

  // ---------- 表格全选 ----------
  await goto('/admin/posts')
  const tableChecks = await evaluate(`(() => {
    const all = document.querySelectorAll('.data-table .check__box')
    return { count: all.length, header: all[0]?.getAttribute('aria-checked') ?? '', native: document.querySelectorAll('.data-table input[type="checkbox"]').length }
  })()`)
  check('table checkboxes rendered', tableChecks.count === 4, `count=${tableChecks.count}`)
  check('no native table checkbox left', tableChecks.native === 0, `native=${tableChecks.native}`)
  check('select-all starts unchecked', tableChecks.header === 'false', `aria-checked=${tableChecks.header}`)

  await evaluate(`document.querySelector('.data-table .check__box').click()`)
  await sleep(500)
  const afterSelectAll = await evaluate(`(() => {
    const all = Array.from(document.querySelectorAll('.data-table .check__box'))
    return {
      checked: all.map((b) => b.getAttribute('aria-checked')),
      bulkBar: document.querySelector('.bulk-bar')?.textContent?.trim() ?? '',
    }
  })()`)
  check(
    'select-all checks every row',
    afterSelectAll.checked.every((v) => v === 'true'),
    JSON.stringify(afterSelectAll.checked),
  )
  check('bulk bar shows the count', afterSelectAll.bulkBar.includes('已选 3 篇'), `bar=${afterSelectAll.bulkBar}`)

  await evaluate(`document.querySelector('.data-table .check__box').click()`)
  await sleep(500)
  const afterUnselectAll = await evaluate(`(() => {
    const all = Array.from(document.querySelectorAll('.data-table .check__box'))
    return {
      checked: all.map((b) => b.getAttribute('aria-checked')),
      bulkBar: Boolean(document.querySelector('.bulk-bar')),
    }
  })()`)
  check(
    'select-all clears every row',
    afterUnselectAll.checked.every((v) => v === 'false') && !afterUnselectAll.bulkBar,
    JSON.stringify(afterUnselectAll),
  )
} finally {
  await send('Page.close').catch(() => {})
  ws.close()
}

console.log(failures.length === 0 ? '\nALL OK' : `\n${failures.length} FAILED`)
process.exit(failures.length === 0 ? 0 : 1)
