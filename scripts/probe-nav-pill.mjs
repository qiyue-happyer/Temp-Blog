/**
 * Checks the active-tab highlight in the header: the pill must sit exactly on
 * the active link, be filled with the button colour, carry white-ish text,
 * actually travel (animate) when the route changes, and replay its entrance
 * when it reappears on a tab it was already parked on.
 *
 * Usage: node probe-nav-pill.mjs <baseUrl>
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
await rpc(ws, ++seq, 'Network.enable')
await rpc(ws, ++seq, 'Network.clearBrowserCookies')
await rpc(ws, ++seq, 'Emulation.setDeviceMetricsOverride', {
  width: 1440,
  height: 900,
  deviceScaleFactor: 1,
  mobile: false,
})

async function goto(path) {
  await rpc(ws, ++seq, 'Page.navigate', { url: base + path })
  await sleep(1200)
}

/**
 * 主题是被 localStorage 记住的，而截图脚本会把它写成 dark。不钉住的话
 * 本探针在深色主题下跑：胶囊反白（245,245,247），断言里的浅色色值全挂。
 * 所以每次导航后显式写回 light 并重载一次。
 */
async function pinLightTheme() {
  await rpc(ws, ++seq, 'Page.navigate', { url: base + '/' })
  await sleep(900)
  await evaluate(`localStorage.setItem('purin.theme', 'light')`)
  await rpc(ws, ++seq, 'Page.reload', { ignoreCache: true })
  await sleep(900)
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

/** Snapshot of the pill plus every link, measured in viewport coordinates. */
const PILL_SNAPSHOT = `(() => {
  const host = document.querySelector('.site-nav__links')
  const pill = document.querySelector('.site-nav__pill')
  const fill = document.querySelector('.site-nav__pill-fill')
  const links = [...document.querySelectorAll('.site-nav__links .site-nav__link')]
  if (!host || !pill) return { missing: true }
  const box = (el) => { const r = el.getBoundingClientRect(); return { x: Math.round(r.x * 100) / 100, y: Math.round(r.y * 100) / 100, w: Math.round(r.width * 100) / 100, h: Math.round(r.height * 100) / 100 } }
  const active = links.find((a) => a.classList.contains('is-active'))
  const pillBox = box(pill)
  const activeBox = active ? box(active) : null
  return {
    pill: pillBox,
    active: active ? active.textContent.trim() : null,
    activeBox,
    activeColor: active ? getComputedStyle(active).color : '',
    activeBg: active ? getComputedStyle(active).backgroundColor : '',
    pillBg: fill ? getComputedStyle(fill).backgroundColor : '',
    fillAnim: fill ? getComputedStyle(fill).animationName : '',
    pillRadius: getComputedStyle(pill).borderRadius,
    pillOpacity: getComputedStyle(pill).opacity,
    animated: pill.classList.contains('is-animated'),
    transition: getComputedStyle(pill).transitionProperty,
    duration: getComputedStyle(pill).transitionDuration,
    transform: getComputedStyle(pill).transform,
    labels: links.map((a) => {
      const r = box(a)
      // Measure the text itself: the link box carries the pill's 12px padding.
      const range = document.createRange()
      range.selectNodeContents(a)
      const t = range.getBoundingClientRect()
      return {
        text: a.textContent.trim(),
        x: r.x,
        w: r.w,
        textX: Math.round(t.x * 100) / 100,
        textW: Math.round(t.width * 100) / 100,
        color: getComputedStyle(a).color,
        bg: getComputedStyle(a).backgroundColor,
      }
    }),
  }
})()`

// ---------- home: pill on 首页 ----------
await pinLightTheme()
await goto('/')
const home = await evaluate(PILL_SNAPSHOT)
check('pill element exists', !home.missing, JSON.stringify(home).slice(0, 120))
check('active tab is 首页', home.active === '首页', `active=${home.active}`)
check('pill is animated after first paint', home.animated === true, `animated=${home.animated}`)
check(
  'pill sits exactly on the active tab',
  home.activeBox !== null &&
    Math.abs(home.pill.x - home.activeBox.x) < 0.6 &&
    Math.abs(home.pill.w - home.activeBox.w) < 0.6,
  JSON.stringify({ pill: home.pill, active: home.activeBox }),
)
check(
  'pill uses the filled button colour',
  home.pillBg === 'rgb(29, 29, 31)',
  `pillBg=${home.pillBg}`,
)
check('pill is a full capsule', parseFloat(home.pillRadius) >= home.pill.h / 2 - 0.5, `radius=${home.pillRadius} h=${home.pill.h}`)
check('active label is white on the dark pill', home.activeColor === 'rgb(255, 255, 255)', `color=${home.activeColor}`)
const inactive = home.labels.filter((l) => l.text !== '首页')
check(
  'inactive labels stay secondary and transparent',
  inactive.every((l) => l.bg === 'rgba(0, 0, 0, 0)' && l.color === 'rgb(110, 110, 115)'),
  JSON.stringify(inactive),
)
check(
  'pill animates transform and width',
  home.transition.includes('transform') && home.transition.includes('width') && home.duration.includes('0.32s'),
  `transition=${home.transition} duration=${home.duration}`,
)

// The 48px label-to-label distance the bar was tuned for must survive the pill padding.
const labelGaps = []
for (let i = 1; i < home.labels.length; i += 1) {
  const prev = home.labels[i - 1]
  labelGaps.push(Math.round(home.labels[i].textX - (prev.textX + prev.textW)))
}
check(
  'label-to-label distance stays 48px',
  labelGaps.every((g) => g === 48),
  JSON.stringify(labelGaps),
)

// ---------- navigate: the pill must travel ----------
await goto('/tags')
const tags = await evaluate(PILL_SNAPSHOT)
check('active tab follows the route', tags.active === '标签', `active=${tags.active}`)
check(
  'pill travelled to the new tab',
  tags.activeBox !== null &&
    Math.abs(tags.pill.x - tags.activeBox.x) < 0.6 &&
    tags.transform !== home.transform,
  JSON.stringify({ from: home.transform, to: tags.transform }),
)

// ---------- mid-flight: a transition is really running ----------
// Click a link and sample immediately: if the pill were re-rendered rather than
// transitioned, the width/transform would already be final on the first frame.
const flight = await evaluate(`(async () => {
  const pill = document.querySelector('.site-nav__pill')
  const link = [...document.querySelectorAll('.site-nav__links .site-nav__link')].find((a) => a.textContent.trim() === '关于')
  const before = getComputedStyle(pill).transform
  link.click()
  await new Promise((r) => setTimeout(r, 90))
  const mid = getComputedStyle(pill).transform
  await new Promise((r) => setTimeout(r, 600))
  const host = document.querySelector('.site-nav__links')
  const active = host.querySelector('.site-nav__link.is-active')
  const pr = pill.getBoundingClientRect()
  const ar = active.getBoundingClientRect()
  return {
    before,
    mid,
    settled: Math.abs(pr.x - ar.x) < 0.6 && Math.abs(pr.width - ar.width) < 0.6,
    active: active.textContent.trim(),
    path: location.pathname,
  }
})()`)
check('clicking a tab navigates', flight.path === '/about', `path=${flight.path}`)
check('pill is mid-transition 90ms after the click', flight.mid !== flight.before && flight.mid !== 'none', JSON.stringify({ before: flight.before, mid: flight.mid }))
check('pill settles on the new tab', flight.settled && flight.active === '关于', JSON.stringify(flight))

// ---------- reappearing on a tab it already sat on ----------
// A post page has no active tab, so the pill parks on wherever it was (首页).
// Coming back to 首页 has zero distance to slide: the fill must still replay
// its entrance, or the return looks like it simply blinks into place.
await goto('/posts/markdown')
const parked = await evaluate(`(() => {
  const pill = document.querySelector('.site-nav__pill')
  const fill = document.querySelector('.site-nav__pill-fill')
  return {
    active: document.querySelectorAll('.site-nav__links .site-nav__link.is-active').length,
    pillOpacity: getComputedStyle(pill).opacity,
    fillAnim: getComputedStyle(fill).animationName,
  }
})()`)
check('a post page has no active tab', parked.active === 0, JSON.stringify(parked))
check('the pill is parked but hidden', parked.pillOpacity === '0', `opacity=${parked.pillOpacity}`)

const reenter = await evaluate(`(async () => {
  const before = document.querySelector('.site-nav__pill-fill')
  const link = [...document.querySelectorAll('.site-nav__links .site-nav__link')].find((a) => a.textContent.trim() === '首页')
  link.click()
  await new Promise((r) => setTimeout(r, 100))
  const after = document.querySelector('.site-nav__pill-fill')
  const style = getComputedStyle(after)
  return {
    path: location.pathname,
    replaced: before !== after,
    anim: style.animationName,
    fillOpacity: style.opacity,
    fillTransform: style.transform,
    pillOpacity: getComputedStyle(document.querySelector('.site-nav__pill')).opacity,
  }
})()`)
check('the fill is re-keyed so the entrance can replay', reenter.replaced === true, JSON.stringify(reenter))
check(
  'the fill replays its entrance when the pill reappears',
  reenter.anim === 'pill-enter' && reenter.fillOpacity !== '1',
  JSON.stringify(reenter),
)

await rpc(ws, ++seq, 'Page.navigate', { url: 'about:blank' })
ws.close()

console.log('')
if (failures.length) {
  console.log(`${failures.length} FAILED: ${failures.join(', ')}`)
  process.exit(1)
}
console.log('ALL OK')
