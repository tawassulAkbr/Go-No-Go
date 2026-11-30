import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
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
afterEach(() => { cleanup(); vi.restoreAllMocks() })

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
  fireEvent.change(screen.getByLabelText('Your name'), { target: { value: 'Alex Khan' } })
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
  await screen.findByText('INSUFFICIENT EVIDENCE')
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
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
  expect(window.localStorage.getItem('gonogo-access-token')).toBeNull()
  expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
})

test('appearance choice persists when the user switches to dark theme', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(window.localStorage.getItem('gonogo-theme')).toBe('dark')
})

test('shows suggestions from the authenticated profile', async () => {
  apiMock({ 'GET /api/market/recommended': () => json({ source: 'project_snapshot', based_on: { skills: ['React'], interests: ['education'] }, results: [card] }) })
  render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: /discover/i }))
  expect(await screen.findByText('Explore what fits you')).toBeTruthy()
  expect(await screen.findByRole('heading', { name: 'Study planner' })).toBeTruthy()
})

test('shows a visible sign out action in the workspace header', async () => {
  apiMock(); render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: 'Sign out of account' }))
  expect(window.localStorage.getItem('gonogo-access-token')).toBeNull()
  expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
})

test('collapses and expands workspace navigation', async () => {
  apiMock(); render(<App />); await signIn()
  fireEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }))
  expect(document.querySelector('.app-shell')?.classList.contains('sidebar-collapsed')).toBe(true)
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }))
  expect(document.querySelector('.app-shell')?.classList.contains('sidebar-collapsed')).toBe(false)
  expect(screen.getByRole('button', { name: 'Collapse sidebar' })).toBeTruthy()
})

test('theme control has clear text without a broken glyph', () => {
  render(<App />)
  expect(screen.getByRole('button', { name: 'Switch to dark theme' }).textContent).toBe('Dark mode')
})
