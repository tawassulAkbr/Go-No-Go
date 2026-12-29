// Run with Node 20+ and Docker Desktop. Add --serial on a slow connection.
const { spawnSync } = require('node:child_process')
const { randomBytes } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const os = require('node:os')
const { setTimeout: sleep } = require('node:timers/promises')

const root = path.resolve(__dirname, '..')
const site = 'http://127.0.0.1:5173'
const model = 'qwen2.5:1.5b-instruct'
const demo = { email: 'demo@example.com', password: 'sample-only' }
const project = 'gonogo-local'
const composeArgs = ['compose', '-p', project, '-f', 'docker-compose.yml',
  '-f', 'scripts/compose.local.yml', '--profile', 'app']
const env = { ...process.env, COMPOSE_DISABLE_ENV_FILE: '1', OLLAMA_MODEL: model }

class DockerCommandError extends Error {}

function docker(args, quiet = false) {
  const res = spawnSync('docker', args, {
    cwd: root, env, encoding: 'utf8', stdio: quiet ? 'pipe' : 'inherit',
    timeout: quiet ? 15000 : undefined,
  })
  if (res.error?.code === 'ENOENT') throw Error('Install Docker Desktop first.')
  if (quiet) return res.status === 0 ? res.stdout.trim() : null
  if (res.error) throw res.error
  if (res.signal || res.status === 130) throw Error('Docker command interrupted.')
  if (res.status !== 0) throw new DockerCommandError('Docker command failed. See the error above.')
}
function compose(...args) { docker([...composeArgs, ...args]) }

async function buildApp(serial) {
  if (!serial) {
    try {
      compose('build')
      return
    } catch (error) {
      if (!(error instanceof DockerCommandError)) throw error
      console.warn('Parallel build failed. Retrying one service at a time using the build cache.')
    }
  }
  // One Compose invocation per target also works with Docker Desktop's Bake builder.
  const config = docker([...composeArgs, 'config', '--format', 'json'], true)
  if (!config) throw Error('Could not read the Compose service list.')
  const targets = Object.entries(JSON.parse(config).services)
    .filter(([, service]) => service.build)
    .map(([name]) => name)
  if (!targets.length) throw Error('No service builds found in the app profile.')
  for (const name of targets) {
    console.log('Building ' + name + '...')
    try {
      compose('build', name)
    } catch (error) {
      if (!(error instanceof DockerCommandError)) throw error
      console.warn('Retrying ' + name + ' in 5 seconds...')
      await sleep(5000)
      compose('build', name)
    }
  }
}

function localKey(name) {
  const dir = path.join(os.homedir(), '.gonogo-local')
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
  const file = path.join(dir, name)
  if (!fs.existsSync(file)) {
    fs.writeFileSync(file, randomBytes(32).toString('hex'), { flag: 'wx', mode: 0o600 })
  }
  const key = fs.readFileSync(file, 'utf8').trim()
  if (!/^[a-f0-9]{64}$/.test(key)) throw Error('Invalid local key in ' + file)
  return key
}

async function request(url, options = {}) {
  return fetch(url, { signal: AbortSignal.timeout(12000), redirect: 'error', ...options })
}
async function ready(url, accept = data => data.status === 'ready') {
  const deadline = Date.now() + 180000
  do {
    try {
      const response = await request(url)
      if (response.ok && accept(await response.json())) return
    } catch { /* Services can restart while migrations run. */ }
    await sleep(2000)
  } while (Date.now() < deadline)
  throw Error('Not ready: ' + url + '. Run node scripts/start-local.cjs logs')
}

// Use the same gateway routes as the browser. Never change an existing password.
async function checkWorkspace() {
  const api = site + '/api'
  await ready(api + '/ready')
  const post = (route, data) => request(api + route, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
  })
  let session = await post('/auth/login', demo)
  if (session.status === 401) {
    const signup = await post('/auth/register', { ...demo, skills: ['Python', 'React'] })
    if (signup.status === 409) throw Error('Demo email already in use. Sign in with your existing password.')
    if (!signup.ok) throw Error('Registration failed: HTTP ' + signup.status)
    session = await post('/auth/login', demo)
  }
  if (!session.ok) throw Error('Login failed: HTTP ' + session.status)
  const token = (await session.json()).access_token
  if (!token) throw Error('No access token returned by the gateway.')
  for (const route of ['/profile', '/ideas', '/market/recommended']) {
    const response = await request(api + route, { headers: { Authorization: 'Bearer ' + token } })
    if (!response.ok) throw Error(route + ' failed: HTTP ' + response.status)
    await response.json()
  }
  console.log('Login, profile, history and recommendations verified via ' + api)
}

async function start() {
  if (Number(process.versions.node.split('.')[0]) < 20) throw Error('Use Node.js 20 or newer.')
  const engine = () => docker(['info', '--format', '{{.OSType}}'], true)
  if (!engine() && process.platform === 'win32') {
    console.log('Starting Docker Desktop...')
    try { docker(['desktop', 'start', '--timeout', '180']) }
    catch { throw Error('Open Docker Desktop, wait for the Linux engine to start, then retry.') }
  }
  if (engine() !== 'linux') throw Error('Start Docker Desktop in Linux containers mode and retry.')
  env.POSTGRES_PASSWORD = localKey('postgres')
  env.LOCAL_JWT_SECRET = localKey('jwt')
  if (process.argv[2] === 'stop') return compose('stop')
  if (process.argv[2] === 'logs') return compose('logs', '--tail', '40')
  compose('config', '--quiet')
  console.log('Starting Go / No-Go. The first build downloads images and model files.')
  await buildApp(process.argv.includes('--serial'))
  compose('up', '-d', '--no-build')
  await checkWorkspace()
  console.log('Sign in at ' + site + ' with demo@example.com / sample-only. Preparing validation...')
  const kb = 'http://127.0.0.1:8106'
  const analyst = 'http://127.0.0.1:8107'
  await ready(kb + '/health', data => data.status === 'ok')
  await ready(analyst + '/health', data => data.status === 'ok')
  const index = await request(kb + '/ready')
  // A partial import can already have cards and a collection. Check completion too.
  const seeded = docker([...composeArgs, 'exec', '-T', 'postgres', 'psql', '-U', 'app', '-d', 'ideas',
    '-Atc', 'SELECT 1 FROM ingestion_runs WHERE error IS NULL AND added + dropped > 0 LIMIT 1'], true)
  if (seeded !== '1' || !index.ok || !(Number((await index.json()).cards) > 0)) {
    console.log('Indexing the bundled project snapshot in PostgreSQL and Qdrant...')
    compose('run', '--rm', '--build', '-T', 'snapshot')
  }
  // Refresh both in-memory views even after a previous interrupted startup.
  for (const endpoint of [kb + '/refresh', analyst + '/recompute']) {
    const response = await request(endpoint, { method: 'POST', signal: AbortSignal.timeout(120000) })
    if (!response.ok) throw Error('Could not refresh ' + endpoint + ': HTTP ' + response.status)
  }
  await ready(kb + '/ready', data => data.status === 'ready' && data.cards > 0)
  await ready(analyst + '/ready', data => data.status === 'ready' && data.cards > 0)
  if (docker([...composeArgs, 'exec', '-T', 'ollama', 'ollama', 'show', model], true) === null) {
    compose('exec', '-T', 'ollama', 'ollama', 'pull', model)
  }
  await ready('http://127.0.0.1:8110/ready', data => data.model === 'ollama')
  console.log('Evidence index and local scorer ready. Open ' + site)
}

if (require.main === module) start().catch(error => {
  console.error(error.message)
  process.exitCode = 1
})
module.exports = { checkWorkspace }
