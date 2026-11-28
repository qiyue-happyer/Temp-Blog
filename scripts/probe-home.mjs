/**
 * 首页版式探针：问候语 hero + 两个「上图下信息」的卡片网格。
 *
 * 用法：node scripts/probe-home.mjs <baseUrl> [--login user pass]
 *
 * 断言的是「结构」而不是像素值：Hero 里有一条按时段变化的问候语、
 * 最近文章与公开资源两块都在、卡片是上图下信息的竖卡、
 * 卡片网格在桌面横排多列而在手机回落单列。
 */
import fs from 'node:fs'

const CDP_URL = 'http://127.0.0.1:9222'
const BASE = process.argv[2] ?? 'http://127.0.0.1:8000'

function argValue(flag) {
  const index = process.argv.indexOf(flag)
  return index > -1 ? process.argv[index + 1] : undefined
}

const GREETINGS = ['夜深了', '早上好', '中午好', '下午好', '晚上好']

let failed = 0

function check(label, ok, detail = '') {
  if (!ok) failed += 1
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${label}${detail ? ` — ${detail}` : ''}`)
}

async function connect() {
  const version = await (await fetch(`${CDP_URL}/json/version`)).json()
  const ws = new WebSocket(version.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve)
    ws.addEventListener('error', reject)
  })
  let seq = 0
  const pending = new Map()
  ws.addEventListener('message', (event) => {
    const message = JSON.parse(event.data)
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message)
      pending.delete(message.id)
    }
  })
  const send = (method, params = {}, sessionId) =>
    new Promise((resolve) => {
      const id = ++seq
      pending.set(id, resolve)
      ws.send(JSON.stringify({ id, method, params, sessionId }))
    })
  const { result } = await send('Target.createTarget', { url: 'about:blank' })
  const attached = await send('Target.attachToTarget', { targetId: result.targetId, flatten: true })
  const sessionId = attached.result.sessionId
  const call = (method, params) => send(method, params, sessionId)
  return { ws, call, targetId: result.targetId }
}

async function evaluate(call, expression) {
  const response = await call('Runtime.evaluate', {
    expression,
    returnByValue: true,
    awaitPromise: true,
  })
  return response.result.result.value
}

const SNAPSHOT = `(() => {
  const round = (n) => Math.round(n * 100) / 100
  const box = (el) => {
    const r = el.getBoundingClientRect()
    return { x: round(r.x), y: round(r.y + window.scrollY), w: round(r.width), h: round(r.height) }
  }
  const heroTitle = document.querySelector('.hero__title')
  const heroTail = document.querySelector('.hero__tail')
  const grids = [...document.querySelectorAll('.section .card-grid')].map((grid) => {
    const cards = [...grid.children]
    return {
      cols: getComputedStyle(grid).gridTemplateColumns.split(' ').filter(Boolean),
      gap: getComputedStyle(grid).columnGap,
      cards: cards.map((card) => {
        const media = card.querySelector('.post-card__cover, .post-card__cover-ph, .file-card__media')
        const title = card.querySelector('.post-card__title, .file-card__name')
        const meta = card.querySelector('.post-meta, .file-card__meta')
        return {
          box: box(card),
          media: media ? box(media) : null,
          titleTop: title ? round(title.getBoundingClientRect().top) : null,
          mediaBottom: media ? round(media.getBoundingClientRect().bottom) : null,
          hasMeta: Boolean(meta),
        }
      }),
    }
  })
  const resources = document.querySelector('.section--resources')
  return {
    path: location.pathname,
    greeting: heroTitle ? heroTitle.textContent.trim() : null,
    tail: heroTail ? heroTail.textContent : null,
    heroH: document.querySelector('.hero') ? box(document.querySelector('.hero')).h : 0,
    headings: [...document.querySelectorAll('.section-head h2')].map((h) => h.textContent.trim()),
    grids,
    resourcesTitle: resources
      ? resources.querySelector('.empty-state__title')?.textContent?.trim() ?? null
      : null,
    resourcesPresent: Boolean(resources),
    adminLinkInEmpty: Boolean(resources?.querySelector('.empty-state a')),
    docH: document.documentElement.scrollHeight,
  }
})()`

async function main() {
  const login = argValue('--login')
  const password = process.argv[process.argv.indexOf('--login') + 2]

  const { ws, call, targetId } = await connect()
  try {
    await call('Page.enable')
    await call('Runtime.enable')
    await call('Network.enable')
    await call('Network.clearBrowserCookies')

    // ---- 匿名视角：1440 桌面 ----
    await call('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    })
    await call('Page.navigate', { url: `${BASE}/` })
    await new Promise((resolve) => setTimeout(resolve, 2200))
    const wide = await evaluate(call, SNAPSHOT)

    console.log('\n[桌面 1440]')
    const greeting = GREETINGS.find((word) => wide.greeting?.startsWith(word))
    check('hero shows a time-of-day greeting', Boolean(greeting), wide.greeting ?? 'null')
    check(
      'greeting is the only line in the hero title',
      Boolean(wide.greeting) && wide.greeting.length <= 24,
      wide.greeting ?? 'null',
    )
    check(
      'hero is a short band, not a full screen',
      wide.heroH > 200 && wide.heroH < 900 * 0.55,
      `heroH=${wide.heroH} vh=900`,
    )
    check(
      'page has the two sections in order',
      JSON.stringify(wide.headings) === JSON.stringify(['最近文章', '公开资源']),
      JSON.stringify(wide.headings),
    )
    check('both sections render a card grid', wide.grids.length === 2, `grids=${wide.grids.length}`)

    const first = wide.grids[0]
    check(
      'cards lay out in a multi-column row on desktop',
      first.cols.length >= 3,
      `cols=${first.cols.length} widths=${first.cols.join(',')}`,
    )
    check(
      'card width stays modest (not a gallery tile)',
      first.cards[0] && first.cards[0].box.w <= 300,
      `w=${first.cards[0]?.box.w}`,
    )
    const stacked = first.cards.every(
      (card) => card.media && card.titleTop !== null && card.titleTop >= card.mediaBottom - 1,
    )
    check('every post card puts the image above the text', stacked, JSON.stringify(first.cards[0]))
    check(
      'post card media keeps the 16:9 box',
      first.cards.every((card) => Math.abs(card.media.w / card.media.h - 16 / 9) < 0.05),
      first.cards.map((card) => `${card.media.w}x${card.media.h}`).join(' '),
    )
    check(
      'post cards show meta under the title',
      first.cards.every((card) => card.hasMeta),
      `cards=${first.cards.length}`,
    )

    const second = wide.grids[1] ?? { cards: [] }
    check(
      'resource cards also stack media over text',
      second.cards.every(
        (card) => card.media && card.titleTop !== null && card.titleTop >= card.mediaBottom - 1,
      ),
      `cards=${second.cards.length}`,
    )
    check(
      'the public-resources section always keeps its slot',
      wide.resourcesPresent === true,
      `present=${wide.resourcesPresent} empty=${wide.resourcesTitle ?? 'has files'}`,
    )
    // 只有空态才有「去网盘开放几个」入口；有文件时这条不适用。
    if (wide.resourcesTitle !== null) {
      check(
        'visitors never get the admin shortcut in the empty state',
        wide.adminLinkInEmpty === false,
        `adminLink=${wide.adminLinkInEmpty}`,
      )
    }

    // ---- 手机视角 ----
    await call('Emulation.setDeviceMetricsOverride', {
      width: 390,
      height: 844,
      deviceScaleFactor: 2,
      mobile: true,
    })
    await call('Page.navigate', { url: `${BASE}/` })
    await new Promise((resolve) => setTimeout(resolve, 2200))
    const narrow = await evaluate(call, SNAPSHOT)

    console.log('\n[手机 390]')
    check(
      'cards fall back to a single column on phones',
      narrow.grids.every((grid) => grid.cols.length === 1),
      narrow.grids.map((grid) => grid.cols.join(',')).join(' | '),
    )
    check(
      'no card is wider than the viewport',
      narrow.grids.every((grid) => grid.cards.every((card) => card.box.x >= 0 && card.box.w <= 390)),
      `max=${Math.max(...narrow.grids.flatMap((grid) => grid.cards.map((card) => card.box.w)))}`,
    )

    // ---- 站长视角：空态给出网盘入口 ----
    if (login && password) {
      console.log('\n[站长]')
      await call('Emulation.setDeviceMetricsOverride', {
        width: 1440,
        height: 900,
        deviceScaleFactor: 1,
        mobile: false,
      })
      await call('Page.navigate', { url: `${BASE}/` })
      await new Promise((resolve) => setTimeout(resolve, 1200))
      // 在页面里登录：这样 refresh cookie 才会落在浏览器上，
      // 之后刷新时 auth.bootstrap() 才能换回 access token。
      const status = await evaluate(
        call,
        `(async () => {
          const res = await fetch('/api/v1/auth/login', {
            method: 'POST',
            headers: { 'content-type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({ username: ${JSON.stringify(login)}, password: ${JSON.stringify(password)} }),
          })
          return res.status
        })()`,
      )
      check('admin login ok', status === 200, `status=${status}`)
      await call('Page.navigate', { url: `${BASE}/` })
      await new Promise((resolve) => setTimeout(resolve, 2400))
      const admin = await evaluate(call, SNAPSHOT)
      if (admin.resourcesTitle !== null) {
        check(
          'admin sees the drive shortcut when nothing is public',
          admin.adminLinkInEmpty === true,
          `adminLink=${admin.adminLinkInEmpty} title=${admin.resourcesTitle}`,
        )
      } else {
        check(
          'admin view still renders the resources section',
          admin.resourcesPresent === true,
          `present=${admin.resourcesPresent} (files are public, no empty state)`,
        )
      }
    }
  } finally {
    await call('Target.closeTarget', { targetId })
    ws.close()
  }

  console.log('')
  if (failed > 0) {
    console.log(`${failed} check(s) FAILED`)
    process.exitCode = 1
  } else {
    console.log('ALL OK')
  }
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
