import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'

const user = { id: 'student-1', email: 'student@example.edu' }
const profile = { user_id: user.id, skills: ['React'], hours_per_week: 12, weeks_available: 8, team_size: 1, compute: 'laptop', goal: 'portfolio', interests: ['education'], version: 1 }
const dimensions = ['demand_pain', 'competition', 'differentiation', 'feasibility', 'risk', 'learning'].map(dimension => ({ dimension, score: 0, confidence: 0, evidence_ids: [], reason: 'The scorer abstained because no validated model output is available.', rubric_version: 'v1', model: 'not_scored', abstained: true }))
const insufficient = { idea_id: 'idea-1', run_id: 'run-1', version: 1, verdict: 'INSUFFICIENT_EVIDENCE', stability: 'STABLE', score: null, confidence: 0.3, gates: { evidence: { status: 'fail', reason: 'Independent evidence is missing', detail: { missing_sources: 1, missing_platforms: 0 } } }, weights: { demand_pain: 25, competition: 20, differentiation: 20, feasibility: 15, risk: 15, learning: 5 }, thresholds: { T_go: 70, T_no: 50, floor: 1.5, min_confidence: 0.5 }, scores: dimensions, weakest_dimension: null, what_would_make_go: [], sensitivity: { runs: 0, flipped: 0, flips: [] }, versions: { engine: 'v1', rubrics: 'v1', profile_weights: 'v1', config: 'v1' }, missing_evidence: ['Need one more independent source'] }

const card = { id: 'card-abc', name: 'Study planner', summary: 'A public project for planning study sessions.', problem: 'Students need a study plan.', customer: 'students', niche_tags: ['education'], stage: 'unknown', source: 'hn', url: 'https://example.com/study-planner', published_at: '2025-01-01T00:00:00Z' }
const eventStream = new Response('id: 1-0\nevent: agent_started\ndata: {"agent":"intake"}\n\nid: 2-0\nevent: needs_answer\ndata: {"question":"Who will use this first?"}\n\n', { headers: { 'Content-Type': 'text/event-stream' } })

function json(data: unknown, status = 200) { return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } }) }

function apiMock(overrides: Record<string, (body: Record<string, unknown> | undefined, method: string) => Response | Promise<Response>> = {}) {
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://localhost')
    const method = init?.method || 'GET'
    const body = init?.body ? JSON.parse(String(init.body)) as Record<string, unknown> : undefined
    const key = `${method} ${url.pathname}`
    if (overrides[key]) return overrides[key](body, method)
    if (key === 'POST /api/auth/login' || key === 'POST /api/auth/register') return json({ access_token: 'test-token', token_type: 'bearer', expires_in: 3600, user })
    if (key === 'GET /api/discover/niches') return json({niches:[{id:'niche_1',name:'Web / Game'}]})
    if (key === 'GET /api/profile') return json(profile)
    if (key === 'GET /api/ideas') return json([])
    if (key === 'GET /api/runs/run-1/events') return eventStream.clone()
    return json({})
  })
  return fetchMock
}

async function signIn() {
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: user.email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secure-password' } })
  fireEvent.click(screen.getByRole('button', { name: /sign in/i }))
  await screen.findByText(/your saved ideas and public market signals/i)
}

beforeEach(() => window.localStorage.clear())
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

test('signs in through the gateway and loads a private workspace', async () => {
  const fetchMock = apiMock()
  render(<App />)
  await signIn()
  expect(fetchMock).toHaveBeenCalledWith('/api/auth/login', expect.objectContaining({ method: 'POST' }))
  expect(window.localStorage.getItem('gonogo-access-token')).toBe('test-token')
  expect(screen.getByText(/connected to gateway/i)).toBeTruthy()
})

test('creates an account with the gateway registration endpoint', async () => {
  const fetchMock = apiMock()
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: /create an account/i }))
  expect(screen.queryByLabelText('Your name')).toBeNull()
  fireEvent.change(screen.getByLabelText(/Your skills/), { target: { value: 'Python, research' } })
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: user.email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secure-password' } })
  fireEvent.click(screen.getByRole('button', { name: /create account/i }))
  await screen.findByText(/your saved ideas and public market signals/i)
  expect(fetchMock).toHaveBeenCalledWith('/api/auth/register', expect.objectContaining({ method: 'POST' }))
  expect(fetchMock).toHaveBeenCalledWith('/api/auth/register', expect.objectContaining({ body: expect.stringContaining('Python') }))
})

test('searches the collected public snapshot and links to the original record', async () => {
  const fetchMock = apiMock({ 'POST /api/discover': () => json({ run_id: 'run-1', state: 'done', results: [card] }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  fireEvent.change(screen.getByLabelText('Search ideas, products, and problems'), { target: { value: 'study planner' } })
  fireEvent.click(screen.getByRole('button', { name: /search snapshot/i }))
  const heading = await screen.findByRole('heading', { name: 'Study planner' })
  expect(heading).toBeTruthy()
  expect(screen.getByRole('link', { name: /original source/i }).getAttribute('href')).toBe(card.url)
  expect(fetchMock).toHaveBeenCalledWith('/api/discover', expect.objectContaining({ method: 'POST' }))
})

test('idea generation uses a curated snapshot niche and requires budget approval', async () => {
  const fetchMock = apiMock({ 'POST /api/discover/ideas': () => json({ results: [] }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  fireEvent.change(screen.getByLabelText('Search ideas, products, and problems'), { target: { value: 'education' } })
  const generate = screen.getByRole('button', { name: /generate ideas/i }) as HTMLButtonElement
  expect(generate.disabled).toBe(true)
  fireEvent.click(screen.getByRole('combobox', { name: 'Project niche' }))
  fireEvent.click(await screen.findByRole('option', { name: 'Web / Game' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'Approve model-call budget' }))
  expect(generate.disabled).toBe(false)
  fireEvent.click(generate)
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/discover/ideas', expect.objectContaining({ body: JSON.stringify({ niche: 'niche_1', approve_budget: true }) })))
})

test('marks a market record saved when its evidence belongs to a saved idea', async () => {
  const saved = { idea_id: 'private-idea-1', version: 1, body: { name: card.name, description: card.summary, evidence: [card] }, verdicts: [] }
  const fetchMock = apiMock({
    'GET /api/ideas': () => json([saved]),
    'POST /api/discover': () => json({ run_id: 'run-1', state: 'done', results: [card] }),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  fireEvent.change(screen.getByLabelText('Search ideas, products, and problems'), { target: { value: 'study planner' } })
  fireEvent.click(screen.getByRole('button', { name: /search snapshot/i }))
  const save = await screen.findByRole('button', { name: 'Already saved' })
  expect((save as HTMLButtonElement).disabled).toBe(true)
  expect(fetchMock).not.toHaveBeenCalledWith('/api/ideas', expect.objectContaining({ method: 'POST' }))
})

test('omits sentence fragments from the displayed audience without changing source records', async () => {
  apiMock({ 'POST /api/discover': () => json({ run_id: 'run-1', state: 'done', results: [{ ...card, customer: 'this to work' }] }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  fireEvent.change(screen.getByLabelText('Search ideas, products, and problems'), { target: { value: 'study planner' } })
  fireEvent.click(screen.getByRole('button', { name: /search snapshot/i }))
  await screen.findByRole('heading', { name: 'Study planner' })
  expect(screen.queryByText('For: this to work')).toBeNull()
})

test('validates through clarification and shows the engine missing-evidence result', async () => {
  const fetchMock = apiMock({
    'POST /api/validate': () => json({ run_id: 'run-1', state: 'needs_answer', question: 'Who will use this first?' }),
    'POST /api/runs/run-1/answer': () => json({ run_id: 'run-1', state: 'done', idea: 'Study planner', idea_id: 'idea-1', version: 1, verdict: insufficient, results: [card] }),
    'GET /api/ideas': () => json([{ idea_id: 'idea-1', version: 1, body: { name: 'Study planner', description: 'A study planner for students.', evidence: [card], run_id: 'run-1' }, verdicts: [insufficient] }]),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getAllByRole('button', { name: /validate/i })[0])
  fireEvent.change(screen.getByLabelText(/Your idea/), { target: { value: 'A study planner for university students.' } })
  fireEvent.click(screen.getByRole('button', { name: /start validation/i }))
  const clarifier = await screen.findByLabelText('Who will use this first?')
  fireEvent.change(clarifier, { target: { value: 'University students' } })
  fireEvent.click(screen.getByRole('button', { name: /continue to verdict engine/i }))
  await screen.findByText('INSUFFICIENT EVIDENCE', {}, { timeout: 8000 })
  expect(screen.getByText('INSUFFICIENT EVIDENCE')).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith('/api/runs/run-1/answer', expect.objectContaining({ method: 'POST' }))
})

test('explains why passed hard gates cannot replace unavailable dimension scores', async () => {
  const unavailable = {
    ...insufficient,
    gates: Object.fromEntries(['evidence', 'feasibility', 'risk', 'duplicate'].map(key => [key, { status: 'pass', reason: 'Gate passed', detail: {} }])),
    scores: dimensions.map(score => ({ ...score, reason: 'Scoring service unavailable; no validated evidence-backed score' })),
    missing_evidence: ['two or more dimensions abstained; gather cited scores'],
  }
  apiMock({
    'POST /api/validate': () => json({ run_id: 'run-1', state: 'needs_answer', question: 'Who will use this first?' }),
    'POST /api/runs/run-1/answer': () => json({ run_id: 'run-1', state: 'done', idea: 'Study planner', idea_id: 'idea-1', version: 1, verdict: unavailable, results: [card] }),
    'GET /api/ideas': () => json([{ idea_id: 'idea-1', version: 1, body: { name: 'Study planner', description: 'A study planner for students.', evidence: [card], run_id: 'run-1' }, verdicts: [unavailable] }]),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getAllByRole('button', { name: /validate/i })[0])
  fireEvent.change(screen.getByLabelText(/Your idea/), { target: { value: 'A study planner for university students.' } })
  fireEvent.click(screen.getByRole('button', { name: /start validation/i }))
  fireEvent.change(await screen.findByLabelText('Who will use this first?'), { target: { value: 'University students' } })
  fireEvent.click(screen.getByRole('button', { name: /continue to verdict engine/i }))
  await screen.findByText(/All six dimension scores are unavailable because the scoring service failed/i)
  expect(screen.getByText('NOT ASSESSED')).toBeTruthy()
  expect(screen.queryByText('STABLE')).toBeNull()
  expect(screen.getByText(/Passing the evidence, feasibility, and risk checks does not score those dimensions/i)).toBeTruthy()
  expect(screen.getByText('Restore the scoring service, then revalidate to generate cited dimension scores.')).toBeTruthy()
})

test('saves the edited profile through the authenticated profile endpoint', async () => {
  const fetchMock = apiMock({ 'PUT /api/profile': body => json({ ...profile, hours_per_week: body?.hours_per_week }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  fireEvent.change(screen.getByLabelText('Hours per week'), { target: { value: '16' } })
  fireEvent.click(screen.getByRole('button', { name: /save profile/i }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/profile', expect.objectContaining({ method: 'PUT', body: expect.stringContaining('16') })))
})

test('approval prompt records a user decision for an optional search', async () => {
  const fetchMock = apiMock({
    'POST /api/discover': () => json({ run_id: 'run-1', state: 'needs_approval', estimated_usd: 0.18 }),
    'POST /api/runs/run-1/approve': () => json({ run_id: 'run-1', state: 'done', results: [card] }),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  fireEvent.click(screen.getByRole('button', { name: /request deep-search approval/i }))
  await screen.findByRole('dialog')
  fireEvent.click(screen.getByRole('button', { name: /approve/i }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/runs/run-1/approve', expect.objectContaining({ method: 'POST', body: '{"decision":true}' })))
})

test('sign out clears the local bearer token', async () => {
  apiMock()
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  fireEvent.click(screen.getByRole('button', { name: 'Account menu' }))
  fireEvent.click(await screen.findByRole('menuitem', { name: 'Sign out' }))
  expect(window.localStorage.getItem('gonogo-access-token')).toBeNull()
  expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
})

test('appearance choice persists when the user switches to dark theme', () => {
  window.localStorage.setItem('gonogo-theme', 'light')
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(window.localStorage.getItem('gonogo-theme')).toBe('dark')
})

test('appearance settings save the chosen theme and reduced motion without changing the profile', async () => {
  const fetchMock = apiMock()
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  fireEvent.click(screen.getByRole('radio', { name: 'Dark' }))
  fireEvent.click(screen.getByRole('checkbox', { name: /reduce motion/i }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(document.documentElement.dataset.motion).toBe('reduce')
  expect(window.localStorage.getItem('gonogo-theme')).toBe('dark')
  expect(window.localStorage.getItem('gonogo-reduce-motion')).toBe('true')
  expect(fetchMock).not.toHaveBeenCalledWith('/api/profile', expect.objectContaining({ method: 'PUT' }))
})

test('system appearance follows the device color scheme', async () => {
  let notifyChange = () => {}
  let dark = true
  vi.stubGlobal('matchMedia', () => ({ get matches() { return dark }, addEventListener: (_: string, listener: () => void) => { notifyChange = listener }, removeEventListener: () => {} }))
  apiMock()
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  fireEvent.click(screen.getByRole('radio', { name: 'System' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  dark = false
  notifyChange()
  await waitFor(() => expect(document.documentElement.dataset.theme).toBe('light'))
  expect(window.localStorage.getItem('gonogo-theme')).toBe('system')
})

test('shows suggestions from the authenticated profile', async () => {
  apiMock({ 'GET /api/market/recommended': () => json({ source: 'project_snapshot', based_on: { skills: ['React'], interests: ['education'] }, results: [card] }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  expect(await screen.findByText('Explore what fits you')).toBeTruthy()
  expect(await screen.findByRole('heading', { name: 'Study planner' })).toBeTruthy()
})

test('keeps one sign out action in the account menu', async () => {
  apiMock(); render(<App />); await signIn()
  expect(screen.queryByRole('button', { name: 'Sign out of account' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Account menu' }))
  fireEvent.click(await screen.findByRole('menuitem', { name: 'Sign out' }))
  expect(window.localStorage.getItem('gonogo-access-token')).toBeNull()
  expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
})

test('collapses and expands workspace navigation', async () => {
  apiMock(); render(<App />); await signIn()
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }))
  fireEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }))
  expect(document.querySelector('.app-shell')?.classList.contains('sidebar-collapsed')).toBe(true)
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }))
  expect(document.querySelector('.app-shell')?.classList.contains('sidebar-collapsed')).toBe(false)
  expect(screen.getByRole('button', { name: 'Collapse sidebar' })).toBeTruthy()
})

test('theme control is an accessible icon button', () => {
  render(<App />)
  expect(screen.getByRole('button', { name: 'Switch to light theme' }).querySelector('svg')).toBeTruthy()
})

test('password visibility is user controlled', () => {
  render(<App />)
  const password = screen.getByLabelText('Password') as HTMLInputElement
  expect(password.type).toBe('password')
  fireEvent.click(screen.getByRole('button', { name: 'Show password' }))
  expect(password.type).toBe('text')
  fireEvent.click(screen.getByRole('button', { name: 'Hide password' }))
  expect(password.type).toBe('password')
})

test('profile tags can be removed and saved in the existing array format', async () => {
  const fetchMock = apiMock({ 'PUT /api/profile': body => json({ ...profile, skills: body?.skills }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  fireEvent.click(screen.getByRole('button', { name: 'Remove React' }))
  fireEvent.change(screen.getByLabelText('Skills, comma separated'), { target: { value: 'Research' } })
  fireEvent.keyDown(screen.getByLabelText('Skills, comma separated'), { key: 'Enter' })
  fireEvent.click(screen.getByRole('button', { name: /save profile/i }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/profile', expect.objectContaining({ body: expect.stringContaining('"skills":["Research"]') })))
})

test('pasted comma-separated skills remain separate saved tags', async () => {
  const fetchMock = apiMock({ 'PUT /api/profile': body => json({ ...profile, skills: body?.skills }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /profile & settings/i }))
  const skills = screen.getByLabelText('Skills, comma separated')
  fireEvent.change(skills, { target: { value: 'Python, design' } })
  fireEvent.blur(skills)
  fireEvent.click(screen.getByRole('button', { name: /save profile/i }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/profile', expect.objectContaining({ body: expect.stringContaining('"skills":["React","Python","design"]') })))
})

test('compare keeps abstained dimensions visibly unscored', async () => {
  const first = { idea_id: 'idea-1', version: 1, body: { name: 'Study planner', description: 'Planning study sessions.' }, verdicts: [insufficient] }
  const second = { idea_id: 'idea-2', version: 1, body: { name: 'Reading planner', description: 'Planning reading sessions.' }, verdicts: [insufficient] }
  const fetchMock = apiMock({
    'GET /api/ideas': () => json([first, second]),
    'GET /api/compare': () => json({ a: first, b: second }),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
  fireEvent.click(screen.getByRole('button', { name: /compare ideas/i }))
  await screen.findByRole('heading', { name: 'Reading planner' })
  expect(screen.getAllByText('Not scored').length).toBeGreaterThan(0)
  expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/api\/compare\?/), expect.anything())
})

test('history exposes column headers and cells to assistive technology', async () => {
  const saved = { idea_id: 'idea-1', version: 1, body: { name: 'Study planner', description: 'Planning study sessions.' }, verdicts: [insufficient] }
  apiMock({ 'GET /api/ideas': () => json([saved]) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByTitle('History'))
  const table = await screen.findByRole('table')
  expect(table.querySelectorAll('[role="columnheader"]').length).toBeGreaterThanOrEqual(4)
  expect(table.querySelectorAll('[role="cell"]').length).toBeGreaterThanOrEqual(4)
})

test('opening an in-progress history idea resumes live run tracking', async () => {
  const inProgress = { idea_id: 'idea-1', version: 1, body: { name: 'Study planner', description: 'Planning study sessions.', run_id: 'run-1' }, verdicts: [] }
  const runningStream = new Response('id: 1-0\nevent: agent_started\ndata: {"agent":"scorer"}\n\n', { headers: { 'Content-Type': 'text/event-stream' } })
  apiMock({
    'GET /api/ideas': () => json([inProgress]),
    'GET /api/runs/run-1': () => json({ run_id: 'run-1', state: 'running', idea: 'Study planner', idea_id: 'idea-1', version: 1 }),
    'GET /api/runs/run-1/events': () => runningStream.clone(),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getByTitle('History'))
  fireEvent.click(await screen.findByRole('button', { name: 'Open Study planner' }))
  expect(await screen.findByText(/LIVE RUN EVENTS/i)).toBeTruthy()
})

test('clarifier timeout keeps the run in live polling mode when backend is still running', async () => {
  apiMock({
    'POST /api/validate': () => json({ run_id: 'run-1', state: 'needs_answer', question: 'Who will use this first?' }),
    'POST /api/runs/run-1/answer': () => json({ detail: 'Gateway timeout' }, 504),
    'GET /api/runs/run-1': () => json({ run_id: 'run-1', state: 'running', idea: 'Study planner', idea_id: 'idea-1', version: 1 }),
  })
  render(<App />); await signIn()
  fireEvent.click(screen.getAllByRole('button', { name: /validate/i })[0])
  fireEvent.change(screen.getByLabelText(/Your idea/), { target: { value: 'A study planner for university students.' } })
  fireEvent.click(screen.getByRole('button', { name: /start validation/i }))
  fireEvent.change(await screen.findByLabelText('Who will use this first?'), { target: { value: 'University students' } })
  fireEvent.click(screen.getByRole('button', { name: /continue to verdict engine/i }))
  expect(await screen.findByText(/LIVE RUN EVENTS/i)).toBeTruthy()
})

const nav=(title:string)=>fireEvent.click(screen.getByTitle(title))
const click=(name:string|RegExp)=>fireEvent.click(screen.getByRole('button',{name}))
const first={idea_id:'a',version:1,body:{name:'First version',run_id:'r1'},verdicts:[{...insufficient,verdict:'GO',score:81}]}
const second={idea_id:'a',version:2,body:{name:'Second version',run_id:'r2'},verdicts:[{...insufficient,verdict:'PIVOT',score:65}]}
test('signing out and into a different account clears the first draft',async()=>{
  let count=0
  apiMock({'POST /api/auth/login':()=>json({access_token:'session-'+(++count),user:count===1?user:{id:'new',email:'new@example.edu'}})})
  render(<App/>); await signIn(); nav('Validate')
  fireEvent.change(screen.getByLabelText(/Your idea/),{target:{value:'Private draft A'}})
  click('Account menu');fireEvent.click(await screen.findByRole('menuitem',{name:'Sign out'}))
  fireEvent.change(screen.getByLabelText('Email address'),{target:{value:'new@example.edu'}})
  fireEvent.change(screen.getByLabelText('Password'),{target:{value:'secure-password'}})
  click(/sign in/i);await screen.findByText('new@example.edu');nav('Validate')
  expect((screen.getByLabelText(/Your idea/) as HTMLTextAreaElement).value).toBe('')
})
test('passes the selected goal without rewriting the saved profile', async()=>{
  const calls=apiMock({'POST /api/validate':()=>json({run_id:'run-1',state:'running'})})
  render(<App/>);await signIn();nav('Validate')
  fireEvent.change(screen.getByLabelText(/Your idea/),{target:{value:'Study automation app'}})
  fireEvent.click(screen.getByRole('combobox',{name:'Project goal'}))
  fireEvent.click(await screen.findByRole('option',{name:'Startup'}))
  click(/start validation/i)
  expect(calls.mock.calls.find(([p])=>p==='/api/validate')?.[1]?.body).toBe(JSON.stringify({idea:'Study automation app',audience:null,goal:'startup'}))
  expect(calls.mock.calls.some(([p,i])=>p==='/api/profile'&&i?.method==='PUT')).toBe(false)
})
test('opening a completed older version keeps its sibling from History',async()=>{
  apiMock({'GET /api/ideas':()=>json([second,first]),'GET /api/runs/r1':()=>json({run_id:'r1',idea_id:'a',version:1,state:'done',idea:'First version',verdict:first.verdicts[0]})})
  render(<App/>);await signIn();nav('History');fireEvent.click(await screen.findByRole('button',{name:'Open First version'}))
  await screen.findByText('Saved version 1');nav('History')
  expect(screen.queryByRole('button',{name:'Open Second version'})).toBeTruthy()
})
test('waiting for an answer in history restores the pending question',async()=>{
  apiMock({'GET /api/ideas':()=>json([{...first,verdicts:[]}]),'GET /api/runs/r1':()=>json({run_id:'r1',idea_id:'a',state:'needs_answer',question:'How many hours?'})})
  render(<App/>);await signIn();nav('History');fireEvent.click(await screen.findByRole('button',{name:'Open First version'}))
  await screen.findByText('How many hours?')
  expect(screen.queryByText('The engine abstained.')).toBeNull()
})
test('post-login 401 removes credential and returns to login',async()=>{
  apiMock({'POST /api/discover':()=>json({detail:'Please log in again'},401)})
  render(<App/>);await signIn();nav('Discover');click(/search snapshot/i)
  await waitFor(()=>expect(window.localStorage.getItem('gonogo-access-token')).toBeNull())
  await screen.findByLabelText('Email address')
  expect(screen.queryByRole('button',{name:'Account menu'})).toBeNull()
})
test('budget stop ends live updates and displays the reset message',async()=>{
  apiMock({'POST /api/validate':()=>json({run_id:'r1',state:'running'}),'GET /api/runs/r1':()=>json({run_id:'r1',state:'budget_exceeded'}),'GET /api/runs/r1/events':()=>new Response('id: 1-0\nevent: stopped_at_budget\ndata: {"scope":"daily"}\n\n')})
  render(<App/>);await signIn();nav('Validate')
  fireEvent.change(screen.getByLabelText(/Your idea/),{target:{value:'Study automation app'}});click(/start validation/i)
  await screen.findByText(/daily budget reached/i)
  expect(screen.queryByText(/LIVE RUN EVENTS/i)).toBeNull()
})

test('the builder prepares a reviewable draft without sending a validation', async () => {
  const requests = apiMock()
  render(<App />)
  await signIn()
  const toggle = screen.getByRole('button', { name: 'Toggle idea builder' })
  if (toggle.getAttribute('aria-expanded') === 'false') fireEvent.click(toggle)
  for (const value of ['Missed deadlines', 'Students', 'Combine course calendars']) {
    fireEvent.change(screen.getByLabelText('Idea builder answer'), { target: { value } })
    fireEvent.click(screen.getByLabelText('Submit answer'))
  }
  fireEvent.click(screen.getByText('Review brief'))
  expect((screen.getByLabelText(/Your idea/) as HTMLTextAreaElement).value).toContain('Combine course calendars')
  expect((screen.getByLabelText('Who is it for?') as HTMLInputElement).value).toBe('Students')
  expect(requests.mock.calls.some(([path])=>path==='/api/validate')).toBe(false)
})

test('workspace search filters saved versions', async () => {
  apiMock({'GET /api/ideas':()=>json([first,second])})
  render(<App />)
  await signIn()
  const search = screen.getByLabelText('Search saved ideas')
  fireEvent.change(search,{target:{value:'Second'}})
  fireEvent.submit(search)
  await screen.findByRole('button',{name:'Open Second version'})
  expect(screen.queryByRole('button',{name:'Open First version'})).toBeNull()
})

test('the brain loader follows the pending request and disappears at the question',async()=>{
  let resolve!: (response: Response)=>void
  apiMock({'POST /api/validate':()=>new Promise<Response>(done=>{resolve=done})})
  render(<App />)
  await signIn()
  nav('Validate')
  fireEvent.change(screen.getByLabelText(/Your idea/),{target:{value:'A class calendar for students'}})
  click(/start validation/i)
  expect(screen.getByRole('status').querySelectorAll('.bulb').length).toBe(5)
  resolve(json({run_id:'demo',state:'needs_answer',question:'Hours available?'}))
  await screen.findByLabelText('Hours available?')
  expect(screen.queryByText(/Validating your idea/i)).toBeNull()
})

test('shows the latest saved cache breakdown and reloads it with the correct version', async () => {
  const checks = {'evidence.demand':'hit','score.demand':'miss','evidence.risk':'bypass'}
  apiMock({
    'GET /api/ideas':()=>json([{...first,cache_checks:checks}]),
    'GET /api/runs/r1':()=>json({run_id:'r1',idea_id:'a',version:1,state:'done',idea:'First version',verdict:first.verdicts[0],cache_checks:checks})
  })
  render(<App/>)
  await signIn()
  await screen.findByText('Latest validation cache')
  expect(screen.getByText('1 Hit')).toBeTruthy()
  expect(screen.getByText('1 Miss')).toBeTruthy()
  expect(screen.getByText('1 Bypassed')).toBeTruthy()
  nav('History')
  fireEvent.click(await screen.findByRole('button',{name:'Open First version'}))
  const title = await screen.findByText('Validation cache')
  fireEvent.click(title)
  const report = within(title.closest('details')!)
  expect(report.getByText('Saved scoring steps')).toBeTruthy()
  expect(report.getByText('Evidence search')).toBeTruthy()
  expect(report.getByText('1 Hit')).toBeTruthy()
})

test('live cache reports deduplicate repeated events and keep layers separate', async () => {
  const hit = 'id: 1-0\nevent: cache_hit\ndata: {"scope":"evidence","group":"demand"}\n\n'
  const miss = 'id: 2-0\nevent: cache_miss\ndata: {"scope":"score","group":"demand"}\n\n'
  apiMock({
    'POST /api/validate':()=>json({run_id:'c',state:'running'}),
    'GET /api/runs/c':()=>json({run_id:'c',state:'running'}),
    'GET /api/runs/c/events':()=>new Response(hit+hit+miss)
  })
  render(<App/>)
  await signIn()
  nav('Validate')
  fireEvent.change(screen.getByLabelText(/Your idea/),{target:{value:'Study planner'}})
  click(/start validation/i)
  await screen.findByText('1 Miss', {}, { timeout: 8000 })
  expect(screen.getByText('1 Hit')).toBeTruthy()
  nav('Discover')
  await waitFor(()=>expect(screen.queryByText('1 Hit')).toBeNull(), { timeout: 8000 })
})

test('labels the cached dataset separately from validation', async()=>{
  apiMock({'POST /api/discover':()=>json({state:'done',snapshot_cache:'hit',results:[card]})})
  render(<App/>)
  await signIn()
  nav('Discover')
  click(/search snapshot/i)
  await screen.findByText('Snapshot cache')
  expect(screen.getByText('Hit')).toBeTruthy()
})
