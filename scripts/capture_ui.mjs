// Capture real pages from the local Kubernetes UI through Edge's DevTools protocol.
// The account is disposable; no password or token is saved with the screenshots.
import { spawn } from 'node:child_process'
import { execFileSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { request as httpRequest } from 'node:http'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

const base = process.env.UI_BASE_URL || 'http://127.0.0.1:18080'
const out = resolve(process.env.UI_CAPTURE_DIR || 'docs/screenshots')
const edge = process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const profile = join(tmpdir(), `gonogo-capture-${process.pid}`)
const pause = ms => new Promise(done => setTimeout(done, ms))
const api = (path, token, options = {}) => new Promise((done, fail) => {
  const url = new URL(`/api${path}`, base)
  const request = httpRequest(url, {
    method: options.method || 'GET',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  }, response => {
    const chunks = []
    response.on('data', chunk => chunks.push(chunk))
    response.on('end', () => {
      try {
        const body = JSON.parse(Buffer.concat(chunks).toString('utf8'))
        if (response.statusCode >= 400) throw new Error(`${path}: HTTP ${response.statusCode} ${JSON.stringify(body).slice(0, 300)}`)
        done(body)
      } catch (error) { fail(new Error(`${path}: HTTP ${response.statusCode} (${response.headers['content-type'] || 'unknown type'}): ${error.message}`)) }
    })
  })
  request.setTimeout(900000, () => request.destroy(new Error(`${path}: request timed out`)))
  request.on('error', fail)
  request.end(options.body)
})

async function connect() {
  const process = spawn(edge, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--window-size=1440,1000', base,
  ], { stdio: 'ignore', windowsHide: true })
  const portFile = join(profile, 'DevToolsActivePort')
  let port
  for (let i = 0; i < 100; i++) {
    if (existsSync(portFile)) { port = Number(readFileSync(portFile, 'utf8').split('\n')[0]); break }
    await pause(200)
  }
  if (!port) throw new Error('Edge DevTools port did not start')
  const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
  const page = pages.find(row => row.type === 'page')
  if (!page) throw new Error('Edge did not open a page')
  const ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((done, fail) => { ws.addEventListener('open', done, { once: true }); ws.addEventListener('error', fail, { once: true }) })
  let nextId = 0
  const pending = new Map()
  ws.addEventListener('message', event => {
    const row = JSON.parse(event.data)
    if (!pending.has(row.id)) return
    const { done, fail } = pending.get(row.id)
    pending.delete(row.id)
    row.error ? fail(new Error(JSON.stringify(row.error))) : done(row.result)
  })
  const send = (method, params = {}) => new Promise((done, fail) => {
    const id = ++nextId
    pending.set(id, { done, fail })
    ws.send(JSON.stringify({ id, method, params }))
  })
  return { process, ws, send }
}

async function main() {
  mkdirSync(out, { recursive: true })
  const suffix = randomBytes(6).toString('hex')
  const email = `capture-${suffix}@example.com`
  const password = randomBytes(18).toString('hex')
  const auditOnly = process.env.CAPTURE_AUDIT_ONLY === '1'
  const session = auditOnly
    ? { access_token: 'ui-layout-audit', user: { id: 'ui-layout-audit', email: 'layout@example.com' } }
    : await api('/auth/register', null, {
      method: 'POST',
      body: JSON.stringify({ email, password, name: 'Project reviewer', skills: ['Python', 'research'], interests: ['education'] }),
    })
  const token = session.access_token
  const market = auditOnly ? { results: [] } : await api('/market/search?q=study&limit=3', token)
  for (const card of (market.results || []).slice(0, 2)) {
    await api('/ideas', token, {
      method: 'POST',
      body: JSON.stringify({ name: card.name, description: (card.summary || card.problem || card.name).slice(0, 4000), audience: card.customer, source: card.source, evidence: [card] }),
    })
  }
  const browser = await connect()
  const { send, ws, process: browserProcess } = browser
  const evaluate = async expression => {
    const row = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
    if (row.exceptionDetails) throw new Error(row.exceptionDetails.text)
    return row.result.value
  }
  const waitFor = async expression => {
    for (let i = 0; i < 60; i++) {
      if (await evaluate(expression)) return
      await pause(500)
    }
    throw new Error(`Timed out waiting for ${expression}`)
  }
  const capture = async (name, captureBeyondViewport = true) => {
    if (process.env.CAPTURE_AUDIT_ONLY === '1' && process.env.CAPTURE_LAYOUT_SHOTS !== '1') return
    await pause(1100)
    const row = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport })
    writeFileSync(join(out, name), Buffer.from(row.data, 'base64'))
    console.log(`Captured ${name}`)
    if (process.env.CAPTURE_THEMES === '1') {
      await evaluate("document.querySelector('.theme-toggle')?.click()")
      await waitFor("document.documentElement.dataset.theme === 'dark'")
      const dark = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport })
      const darkName = name.replace(/\.png$/, '-dark.png')
      writeFileSync(join(out, darkName), Buffer.from(dark.data, 'base64'))
      console.log(`Captured ${darkName}`)
      await evaluate("document.querySelector('.theme-toggle')?.click()")
      await waitFor("document.documentElement.dataset.theme === 'light'")
    }
  }
  const nav = async label => {
    const clicked = await evaluate(`(() => { const button = [...document.querySelectorAll('nav .nav-item, .sidebar-bottom .nav-item')].find(el => el.textContent.includes(${JSON.stringify(label)})); button?.click(); return Boolean(button) })()`)
    if (!clicked) throw new Error(`Navigation missing: ${label}`)
    await waitFor(`document.querySelector('.breadcrumb b')?.textContent === ${JSON.stringify(label)}`)
  }
  try {
    await send('Page.enable')
    await send('Runtime.enable')
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
    await waitFor("document.querySelector('.auth-card') !== null")
    await capture('08-ui-login.png')
    if (process.env.CAPTURE_LAYOUT_SHOTS === '1') {
      await send('Emulation.setDeviceMetricsOverride', { width: 375, height: 850, deviceScaleFactor: 1, mobile: false })
      await capture('08-ui-login-mobile.png')
      await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
    }
    await evaluate(`localStorage.setItem('gonogo-access-token', ${JSON.stringify(token)}); localStorage.setItem('gonogo-session-user', ${JSON.stringify(JSON.stringify(session.user))}); location.reload()`)
    await waitFor("document.querySelector('.breadcrumb b')?.textContent === 'Overview' && !document.querySelector('.workspace-loading')")
    await capture('09-ui-overview.png')
    await nav('Profile')
    await capture('10-ui-profile.png')
    await nav('Discover')
    await capture('11-ui-discover.png')
    const changed = await evaluate(`(() => { const input = document.querySelector('#niche'); if (!input) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, 'study'); input.dispatchEvent(new Event('input', {bubbles:true})); return true })()`)
    if (!changed) throw new Error('Discover search field missing')
    await evaluate("document.querySelector('.discover-form button')?.click()")
    if (!auditOnly) await waitFor("document.querySelectorAll('.idea-cards .discovery-card').length > 0")
    await capture('12-ui-discover-results.png')
    await nav('Validate')
    await capture('13-ui-validate.png')
    await nav('History')
    if (!auditOnly) await waitFor("document.querySelectorAll('.history-table .table-row').length >= 2")
    await capture('14-ui-history.png')
    await nav('Compare')
    if (!auditOnly) {
      await evaluate("document.querySelector('.compare-action')?.click()")
      await waitFor("document.querySelector('.compare-panel') !== null")
    }
    await capture('15-ui-compare.png')
    if (!auditOnly) {
      const directSignOut = await evaluate("(() => { const button = [...document.querySelectorAll('button')].find(el => el.textContent.trim() === 'Sign out'); button?.click(); return Boolean(button) })()")
      if (!directSignOut) {
        await evaluate("document.querySelector('[aria-label=\"Account menu\"]')?.click()")
        await waitFor("[...document.querySelectorAll('[role=\"menuitem\"]')].some(el => el.textContent.includes('Sign out'))")
        await evaluate("[...document.querySelectorAll('[role=\"menuitem\"]')].find(el => el.textContent.includes('Sign out'))?.click()")
      }
      await waitFor("document.querySelector('.auth-card') !== null && localStorage.getItem('gonogo-access-token') === null")
      await evaluate(`(() => {
        const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set
        for (const [selector, value] of [['.auth-card input[type=email]', ${JSON.stringify(email)}], ['.auth-card input[type=password]', ${JSON.stringify(password)}]]) {
          const field = document.querySelector(selector)
          if (!field) throw new Error('Sign-in field missing: ' + selector)
          setValue.call(field, value)
          field.dispatchEvent(new Event('input', { bubbles: true }))
        }
        document.querySelector('.auth-card').requestSubmit()
      })()`)
      await waitFor("document.querySelector('.breadcrumb b')?.textContent === 'Overview' && !document.querySelector('.workspace-loading')")
      console.log('Browser sign out and sign in succeeded.')
    }
    if (process.env.CAPTURE_AUDIT === '1') {
      const audit = []
      for (const width of [375, 768, 1024, 1440]) {
        await send('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: false })
        for (const label of ['Overview', 'Discover', 'Validate', 'History', 'Compare', 'Profile']) {
          await nav(label)
          await pause(500)
          if (width === 375 && process.env.CAPTURE_LAYOUT_SHOTS === '1') await capture(`${label.toLowerCase()}-mobile.png`)
          const result = await evaluate(`(() => {
            const small = [...document.querySelectorAll('body *')].filter(el => {
              const text = [...el.childNodes].some(node => node.nodeType === 3 && node.textContent.trim())
              const style = getComputedStyle(el)
              return text && el.getClientRects().length && style.visibility !== 'hidden' && Number.parseFloat(style.fontSize) < 12
            }).slice(0, 12).map(el => ({ tag: el.tagName.toLowerCase(), className: el.className?.baseVal || el.className || '', size: getComputedStyle(el).fontSize, text: el.textContent.trim().slice(0, 40) }))
            const overflow = [...document.querySelectorAll('body *')].filter(el => {
              const rect = el.getBoundingClientRect()
              return rect.width && rect.right > innerWidth + 1 && getComputedStyle(el).position !== 'fixed'
            }).slice(0, 8).map(el => ({ tag: el.tagName.toLowerCase(), className: el.className?.baseVal || el.className || '', right: Math.round(el.getBoundingClientRect().right) }))
            return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth, small, overflow }
          })()`)
          audit.push({ page: label, ...result })
        }
      }
      if (process.env.CAPTURE_AUDIT_ONLY !== '1') writeFileSync(join(out, 'ui-audit.json'), JSON.stringify(audit, null, 2))
      console.log(JSON.stringify(audit.filter(row => row.scrollWidth > row.width || row.small.length)))
      console.log(`Responsive audit: ${audit.filter(row => row.scrollWidth > row.width || row.small.length).length} views need review`)
      await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false })
    }
    if (process.env.CAPTURE_VALIDATE === '1') {
      const started = await api('/validate', token, {
        method: 'POST',
        body: JSON.stringify({ idea: 'A study planner that helps university students organize assignments and deadlines', audience: 'university students' }),
      })
      let state = started
      for (let i = 0; i < 300; i++) {
        if (state.phase === 'WAIT_USER') {
          state = await api(`/runs/${state.run_id}/answer`, token, { method: 'POST', body: JSON.stringify({ answer: '64 hours' }) })
        }
        if (state.phase === 'CARD') break
        if (state.phase === 'WAIT_APPROVAL' || state.phase === 'STOPPED') throw new Error(`Validate stopped at ${state.phase}`)
        await pause(3000)
        state = await api(`/runs/${started.run_id}`, token)
      }
      if (state.phase !== 'CARD') throw new Error('Validate did not finish within 15 minutes')
      const scores = state.verdict?.scores || []
      console.log(`Validate: ${state.verdict?.verdict}; ${scores.length} scores; ${scores.filter(row => row.abstained).length} abstentions`)
      await nav('History')
      await evaluate("document.querySelector('[aria-label=\"Refresh workspace\"]')?.click()")
      await waitFor("document.querySelectorAll('.history-table .table-row').length >= 3")
      await evaluate("document.querySelector('.history-table .table-row')?.click()")
      await waitFor("document.querySelector('.verdict-result') !== null")
      await capture('16-ui-verdict-card.png')
      await evaluate("[...document.querySelectorAll('.verdict-bottom button')].find(button => button.textContent.includes('Challenge'))?.click()")
      await waitFor("document.querySelector('.challenge-panel') !== null")
      await capture('17-ui-challenge-form.png')
      await evaluate("[...document.querySelectorAll('.verdict-bottom button')].find(button => button.textContent.includes('What-if'))?.click()")
      await waitFor("document.querySelector('.whatif-panel') !== null")
      await capture('18-ui-whatif-panel.png')
    }
    if (process.env.CAPTURE_JENKINS === '1') {
      const password = execFileSync('docker', ['exec', 'jenkins', 'cat', '/var/jenkins_home/secrets/initialAdminPassword'], { encoding: 'utf8' }).trim()
      const authorization = Buffer.from(`admin:${password}`).toString('base64')
      await send('Network.enable')
      await send('Network.setExtraHTTPHeaders', { headers: { Authorization: `Basic ${authorization}` } })
      await send('Page.navigate', { url: 'http://127.0.0.1:8081/job/go-no-go-dev/' })
      await waitFor("document.title.includes('Jenkins') && document.body?.innerText.includes('go-no-go-dev')")
      await capture('19-jenkins-dev-job.png')
      const buildNumber = process.env.CAPTURE_JENKINS_BUILD
      if (buildNumber) {
        if (!/^\d+$/.test(buildNumber)) throw new Error('CAPTURE_JENKINS_BUILD must be numeric')
        await send('Page.navigate', { url: `http://127.0.0.1:8081/job/go-no-go-dev/${buildNumber}/` })
        await waitFor("document.readyState === 'complete' && document.body?.innerText.length > 200")
        await capture(`${buildNumber}-jenkins-build-success.png`)
        await send('Page.navigate', { url: `http://127.0.0.1:8081/job/go-no-go-dev/${buildNumber}/console` })
        await waitFor("document.body?.innerText.includes('Finished: SUCCESS')")
        await evaluate('window.scrollTo(0, document.body.scrollHeight)')
        await capture(`${buildNumber}-jenkins-build-console.png`, false)
      }
      await send('Network.setExtraHTTPHeaders', { headers: {} })
    }
    console.log(auditOnly ? `Layout audit used an empty local UI session; ${process.env.CAPTURE_LAYOUT_SHOTS === '1' ? 'layout screenshots were written' : 'no screenshots were written'}.` : 'All screenshots came from the live local UI and a disposable account.')
  } finally {
    ws.close()
    browserProcess.kill()
    if (browserProcess.exitCode === null) await new Promise(done => browserProcess.once('exit', done))
    rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 })
  }
}

try {
  await main()
} catch (error) {
  console.error(error)
  process.exitCode = 1
}
