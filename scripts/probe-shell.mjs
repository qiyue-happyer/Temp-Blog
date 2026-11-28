const CDP = 'http://127.0.0.1:9222'
const base = process.argv[2] ?? 'http://127.0.0.1:8000'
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
await rpc('Network.clearBrowserCookies')
await rpc('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false })

const results = []
function check(name, ok, detail = '') {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${detail ? ` — ${detail}` : ''}`)
  results.push(ok)
}

async function goto(path) {
  await rpc('Page.navigate', { url: base + path })
  await sleep(1400)
}

// anonymous reading pages must keep the header
for (const path of ['/', '/tags', '/about', '/links', '/search']) {
  await goto(path)
  const info = await evaluate(`({ header: !!document.querySelector('.site-header'), nav: document.querySelectorAll('.site-nav__any, .site-nav').length, pages: document.querySelectorAll('.page-shell').length })`)
  check(`header present on ${path}`, info.header === true, JSON.stringify(info))
}

// login and admin must not double up on chrome
await goto('/login')
const login = await evaluate(`({ header: !!document.querySelector('.site-header'), main: !!document.querySelector('main.login-page') })`)
check('login page has no site header', login.header === false, JSON.stringify(login))
check('login page still renders', login.main === true, JSON.stringify(login))

// scrollbar stability: moving the header out of the shell must not change layout width
await goto('/')
const homeGeom = await evaluate(`({ navX: Math.round(document.querySelector('.site-nav').getBoundingClientRect().x * 100) / 100, brandX: Math.round(document.querySelector('.site-nav__brand').getBoundingClientRect().x * 100) / 100, clientWidth: document.documentElement.clientWidth, shellTop: Math.round(document.querySelector('.page-shell').getBoundingClientRect().top) })`)
await goto('/about')
const aboutGeom = await evaluate(`({ navX: Math.round(document.querySelector('.site-nav').getBoundingClientRect().x * 100) / 100, brandX: Math.round(document.querySelector('.site-nav__brand').getBoundingClientRect().x * 100) / 100, clientWidth: document.documentElement.clientWidth, shellTop: Math.round(document.querySelector('.page-shell').getBoundingClientRect().top) })`)
check('nav geometry identical across pages', homeGeom.navX === aboutGeom.navX && homeGeom.brandX === aboutGeom.brandX, `${JSON.stringify(homeGeom)} vs ${JSON.stringify(aboutGeom)}`)
check('shell starts right under the 48px nav', aboutGeom.shellTop === 48, `shellTop=${aboutGeom.shellTop}`)

// footer still pinned to the bottom of the viewport on a genuinely short page
await goto('/this-page-does-not-exist')
const shortPage = await evaluate(`({ docH: document.documentElement.scrollHeight, vh: window.innerHeight, footerBottom: Math.round(document.querySelector('.site-footer').getBoundingClientRect().bottom) })`)
check('short page fills the viewport with the footer at the bottom', shortPage.docH >= shortPage.vh && shortPage.docH <= shortPage.vh + 4, JSON.stringify(shortPage))
check('footer sits at the very bottom', Math.abs(shortPage.footerBottom - shortPage.docH) <= 2, JSON.stringify(shortPage))

ws.close()
const failed = results.filter((r) => !r).length
console.log('')
console.log(failed ? `${failed} FAILED` : 'ALL OK')
process.exit(failed ? 1 : 0)
