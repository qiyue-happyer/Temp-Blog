/**
 * Checks the public header's mobile menu, now driven by Reka Collapsible.
 *
 * Asserts: the trigger is a real button exposing aria-expanded/aria-controls,
 * the panel is absent/closed while shut, opens on click, lists every nav link,
 * closes itself after navigating, and does not exist on desktop widths.
 *
 * Usage: node probe-header.mjs <baseUrl>
 */
const CDP = 'http://127.0.0.1:9222'
const base = process.argv[2] ?? 'http://127.0.0.1:8000'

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

let seq = 0
const failures = []
function check(name, ok, detail = '') {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  if (!ok) failures.push(name)
}

const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: 'PUT' })).json()
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((r) => ws.addEventListener('open', r, { once: true }))
await rpc(ws, ++seq, 'Page.enable')
await rpc(ws, ++seq, 'Runtime.enable')
// 这个探针断言的全是「匿名访客看到什么」。Chrome 9222 是常驻实例，别的探针
// （e2e / probe:ui / probe:fields）会在里面登录并留下 refresh cookie，不清干净的
// 话本探针会以站长身份跑，导航多出「归档」、/archive 直接放行，六条断言全挂。
await rpc(ws, ++seq, 'Network.enable')
await rpc(ws, ++seq, 'Network.clearBrowserCookies')

async function viewport(width, height) {
  await rpc(ws, ++seq, 'Emulation.setDeviceMetricsOverride', {
    width,
    height,
    deviceScaleFactor: 1,
    mobile: width < 700,
  })
}

async function goto(path) {
  await rpc(ws, ++seq, 'Page.navigate', { url: base + path })
  await sleep(1500)
}

async function evaluate(expression) {
  const res = await rpc(ws, ++seq, 'Runtime.evaluate', {
    expression,
    returnByValue: true,
    awaitPromise: true,
  })
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text)
  return res.result.value
}

// ---------- mobile ----------
await viewport(390, 844)
await goto('/')

const closed = await evaluate(`(() => {
  const trigger = document.querySelector('.site-nav__toggle')
  const panel = document.querySelector('.site-nav__mobile')
  return {
    tag: trigger?.tagName ?? '',
    expanded: trigger?.getAttribute('aria-expanded') ?? '',
    controls: trigger?.getAttribute('aria-controls') ?? '',
    panelPresent: Boolean(panel),
    panelHiddenAttr: panel ? panel.hasAttribute('hidden') : null,
    panelDisplay: panel ? getComputedStyle(panel).display : '',
    desktopLinksHidden: getComputedStyle(document.querySelector('.site-nav__links')).display,
    toggleVisible: getComputedStyle(trigger).display,
  }
})()`)
check('mobile trigger is a button', closed.tag === 'BUTTON', JSON.stringify(closed))
check('mobile trigger starts collapsed', closed.expanded === 'false', `aria-expanded=${closed.expanded}`)
check('mobile trigger has aria-controls', Boolean(closed.controls), `controls=${closed.controls}`)
check('mobile panel is not visible while closed', !closed.panelPresent || closed.panelHiddenAttr === true || closed.panelDisplay === 'none', JSON.stringify({ present: closed.panelPresent, hidden: closed.panelHiddenAttr, display: closed.panelDisplay }))
check('desktop links collapse at this width', closed.desktopLinksHidden === 'none', `display=${closed.desktopLinksHidden}`)
check('toggle is visible at this width', closed.toggleVisible !== 'none', `display=${closed.toggleVisible}`)

const opened = await evaluate(`(async () => {
  const trigger = document.querySelector('.site-nav__toggle')
  trigger.click()
  await new Promise((r) => setTimeout(r, 350))
  const panel = document.querySelector('.site-nav__mobile')
  const triggerAfter = document.querySelector('.site-nav__toggle')
  return {
    expanded: triggerAfter.getAttribute('aria-expanded') ?? '',
    state: triggerAfter.getAttribute('data-state') ?? '',
    panelPresent: Boolean(panel),
    panelId: panel?.id ?? '',
    controls: triggerAfter.getAttribute('aria-controls') ?? '',
    label: panel?.getAttribute('aria-labelledby') ?? '',
    display: panel ? getComputedStyle(panel).display : '',
    links: panel ? [...panel.querySelectorAll('.site-nav__link')].map((a) => a.textContent.trim()) : [],
  }
})()`)
check('mobile panel opens on click', opened.expanded === 'true' && opened.panelPresent, JSON.stringify(opened))
check('open trigger exposes data-state=open', opened.state === 'open', `state=${opened.state}`)
check('aria-controls points at the panel', Boolean(opened.panelId) && opened.controls === opened.panelId, `controls=${opened.controls} panel=${opened.panelId}`)
check('mobile panel renders as flex', opened.display === 'flex', `display=${opened.display}`)
check(
  'mobile panel lists every public nav entry',
  JSON.stringify(opened.links) === JSON.stringify(['首页', '标签', '关于', '友链', '搜索']),
  JSON.stringify(opened.links),
)

const navResult = await evaluate(`(async () => {
  const panel = document.querySelector('.site-nav__mobile')
  const link = [...panel.querySelectorAll('.site-nav__link')].find((a) => a.textContent.trim() === '标签')
  link.click()
  await new Promise((r) => setTimeout(r, 900))
  const after = document.querySelector('.site-nav__mobile')
  return {
    path: location.pathname,
    expanded: document.querySelector('.site-nav__toggle')?.getAttribute('aria-expanded') ?? '',
    // Reka keeps the panel mounted and hides it, so "closed" means hidden or gone.
    panelHidden: after ? after.hasAttribute('hidden') || getComputedStyle(after).display === 'none' : true,
    panelState: after?.getAttribute('data-state') ?? 'unmounted',
    active: [...document.querySelectorAll('.site-nav__mobile .site-nav__link.is-active')].map((a) => a.textContent.trim()),
  }
})()`)
check('following a mobile link navigates', navResult.path === '/tags', `path=${navResult.path}`)
check('mobile panel closes after navigation', navResult.expanded === 'false' && navResult.panelHidden, JSON.stringify(navResult))

// ---------- desktop ----------
await viewport(1440, 900)
await goto('/')
const desktop = await evaluate(`(() => {
  const toggle = document.querySelector('.site-nav__toggle')
  const panel = document.querySelector('.site-nav__mobile')
  return {
    toggleDisplay: toggle ? getComputedStyle(toggle).display : 'missing',
    linksDisplay: getComputedStyle(document.querySelector('.site-nav__links')).display,
    links: [...document.querySelectorAll('.site-nav__links .site-nav__link')].map((a) => a.textContent.trim()),
    panelPresent: Boolean(panel),
    panelHidden: panel ? panel.hasAttribute('hidden') || getComputedStyle(panel).display === 'none' : true,
  }
})()`)
check('desktop hides the toggle button', desktop.toggleDisplay === 'none', `display=${desktop.toggleDisplay}`)
check('desktop shows the nav links', desktop.linksDisplay === 'flex', `display=${desktop.linksDisplay}`)
check('desktop lists every public nav entry', JSON.stringify(desktop.links) === JSON.stringify(['首页', '标签', '关于', '友链']), JSON.stringify(desktop.links))
// 归档是站长自己的浏览工具，路人既看不到入口，也不能直连进去。
check('anonymous visitors never see the archive entry', !desktop.links.includes('归档'), JSON.stringify(desktop.links))
check('desktop keeps the mobile panel hidden', desktop.panelHidden, JSON.stringify({ present: desktop.panelPresent }))

// ---------- owner-only archive ----------
// A signed-out browser typing /archive must land on the login screen, not on
// the archive itself: hiding the nav entry alone would be security theatre.
await goto('/archive')
const archiveGuard = await evaluate(`({
  path: location.pathname,
  search: location.search,
  hasArchiveHeading: Boolean([...document.querySelectorAll('h1')].find((h) => h.textContent.trim() === '归档')),
})`)
check('anonymous /archive redirects to login', archiveGuard.path === '/login', JSON.stringify(archiveGuard))
check('redirect keeps the intended destination', archiveGuard.search.includes('redirect=%2Farchive') || archiveGuard.search.includes('redirect=/archive'), `search=${archiveGuard.search}`)
check('anonymous /archive renders no archive content', !archiveGuard.hasArchiveHeading, JSON.stringify(archiveGuard))

await rpc(ws, ++seq, 'Page.navigate', { url: 'about:blank' })
ws.close()

console.log('')
if (failures.length) {
  console.log(`${failures.length} FAILED: ${failures.join(', ')}`)
  process.exit(1)
}
console.log('ALL OK')
