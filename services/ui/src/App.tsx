import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiRequest, clearSession, saveSession, sessionToken, sessionUser, streamRunEvents, type ApiEvent, type ApiUser, type Session } from './api'

type Page = 'Overview' | 'Discover' | 'Validate' | 'History' | 'Compare' | 'Profile'
type Verdict = 'GO' | 'PIVOT' | 'NO-GO' | 'INSUFFICIENT EVIDENCE'
type Dimension = { name: string; score: number; confidence?: number; reason: string; evidenceIds: string[]; abstained: boolean }
type Gate = { status: 'pass' | 'fail'; reason: string; detail?: Record<string, unknown> }
type MarketCard = { id: string; name: string; summary: string; problem: string; customer: string; niche_tags: string[]; source: string; url: string; published_at: string | null }
type Idea = { id: string; name: string; category: string; description: string; verdict: Verdict; score: number | null; date: string; dimensions: Dimension[]; version: number; sourceCount: number; confidence: number; stability: 'STABLE' | 'BORDERLINE'; weights: Record<string, number>; gates: Record<string, Gate>; missing: string[]; evidence: MarketCard[]; runId?: string }
type Profile = { skills: string; hours: string; weeks: string; team: string; compute: string; goal: string; interests: string }
type Approval = { runId: string; cost: number; reason: string; validate?: boolean }
type RunResponse = { run_id: string; state: string; question?: string; approval_id?: string; estimated_usd?: number; results?: MarketCard[]; verdict?: Record<string, unknown>; idea?: string; idea_id?: string; version?: number }
type GeneratedCandidate = { id: string; title: string; description: string; target_user: string; gap_id: string; evidence_ids: string[]; estimated_hours: number; skills: string[]; short_reason: string; validation_required: boolean; idea_id?: string; validation_run_id?: string; verdict?: { verdict: string; score?: number | null; confidence?: number } | null }
type JsonRecord = Record<string, unknown>

function asRecord(value: unknown): JsonRecord { return value && typeof value === 'object' && !Array.isArray(value) ? value as JsonRecord : {} }
function fieldText(record: JsonRecord, key: string, fallback = ''): string { const value = record[key]; return value == null ? fallback : String(value) }
function fieldNumber(record: JsonRecord, key: string, fallback = 0): number { const value = Number(record[key]); return Number.isFinite(value) ? value : fallback }

const defaultProfile: Profile = { skills: '', hours: '10', weeks: '8', team: 'Solo', compute: 'Laptop', goal: 'Portfolio', interests: '' }
const dimensionNames: Record<string, string> = { demand_pain: 'Demand & pain', competition: 'Competition', differentiation: 'Differentiation', feasibility: 'Feasibility', risk: 'Risk', learning: 'Learning value' }
const navItems: { name: Page; icon: string }[] = [{ name: 'Overview', icon: '◫' }, { name: 'Discover', icon: '✳' }, { name: 'Validate', icon: '⌕' }, { name: 'History', icon: '◷' }, { name: 'Compare', icon: '⇄' }]

function parseProfile(value: Record<string, unknown>): Profile {
  return { skills: Array.isArray(value.skills) ? value.skills.join(', ') : '', hours: String(value.hours_per_week ?? 10), weeks: String(value.weeks_available ?? 8), team: Number(value.team_size) > 1 ? `${value.team_size} people` : 'Solo', compute: value.compute === 'free_gpu' ? 'Cloud credits' : value.compute === 'paid' ? 'Paid compute' : 'Laptop', goal: value.goal === 'course_project' ? 'Course project' : String(value.goal || 'portfolio').replace(/^./, ch => ch.toUpperCase()), interests: Array.isArray(value.interests) ? value.interests.join(', ') : '' }
}

function toIdea(row: JsonRecord): Idea {
  const body = asRecord(row.body ?? row)
  const storedVerdicts = Array.isArray(row.verdicts) ? row.verdicts : Array.isArray(body.verdicts) ? body.verdicts : []
  const firstStoredVerdict = asRecord(storedVerdicts[0])
  const verdict = asRecord(row.verdict ?? (typeof firstStoredVerdict.verdict === "string" ? firstStoredVerdict : firstStoredVerdict.verdict) ?? body.verdict)
  const rawScores = Array.isArray(verdict.scores) ? verdict.scores : []
  const dimensions = rawScores.map((item: unknown) => {
    const score = asRecord(item)
    const key = fieldText(score, 'dimension')
    return { name: dimensionNames[key] || key, score: fieldNumber(score, 'score'), confidence: fieldNumber(score, 'confidence'), reason: fieldText(score, 'reason', 'No model score is available; the engine abstained.'), evidenceIds: Array.isArray(score.evidence_ids) ? score.evidence_ids.map(String) : [], abstained: Boolean(score.abstained) }
  })
  const rawEvidence = Array.isArray(body.evidence) ? body.evidence : []
  const evidence = rawEvidence.map(asRecord).filter(card => card.url && (card.name || card.evidence_id)).map(card => ({ id: fieldText(card, 'id') || fieldText(card,'evidence_id'), name: fieldText(card, 'name') || fieldText(card,'evidence_id'), summary: fieldText(card, 'summary') || fieldText(card,'quote'), problem: fieldText(card, 'problem'), customer: fieldText(card, 'customer', 'Unspecified'), niche_tags: Array.isArray(card.niche_tags) ? card.niche_tags.map(String) : [], source: fieldText(card, 'source', 'unknown'), url: fieldText(card, 'url'), published_at: fieldText(card, 'published_at') || null }))
  const rawVerdict = fieldText(verdict, 'verdict', 'INSUFFICIENT_EVIDENCE')
  const scoreValue = verdict.score == null ? null : fieldNumber(verdict, 'score')
  const weights = asRecord(verdict.weights) as Record<string, number>
  const gates = asRecord(verdict.gates) as Record<string, Gate>
  const missing = Array.isArray(verdict.missing_evidence) ? verdict.missing_evidence.map(String) : []
  return { id: fieldText(row, 'idea_id') || fieldText(body, 'idea_id') || fieldText(body, 'id'), name: fieldText(body, 'name') || fieldText(body, 'idea', 'Untitled idea'), category: fieldText(body, 'category') || fieldText(body, 'source', 'Your idea'), description: fieldText(body, 'description') || fieldText(body, 'idea'), verdict: rawVerdict.replaceAll('_', ' ') as Verdict, score: scoreValue, date: row.created_at ? new Date(String(row.created_at)).toLocaleDateString() : `Version ${fieldNumber(row, 'version', 1)}`, dimensions, version: fieldNumber(row, 'version', fieldNumber(verdict, 'version', 1)), sourceCount: evidence.length, confidence: fieldNumber(verdict, 'confidence'), stability: verdict.stability === 'BORDERLINE' ? 'BORDERLINE' : 'STABLE', weights, gates, missing, evidence, runId: fieldText(body, 'run_id') || fieldText(verdict, 'run_id') }
}

function toMarketCard(card: JsonRecord): MarketCard { return { id: fieldText(card, 'id'), name: fieldText(card, 'name'), summary: fieldText(card, 'summary'), problem: fieldText(card, 'problem'), customer: fieldText(card, 'customer', 'Unspecified'), niche_tags: Array.isArray(card.niche_tags) ? card.niche_tags.map(String) : [], source: fieldText(card, 'source'), url: fieldText(card, 'url'), published_at: fieldText(card, 'published_at') || null } }

function uiProfile(profile: Profile, userId: string) {
  return { user_id: userId, skills: profile.skills.split(',').map(item => item.trim()).filter(Boolean), hours_per_week: Number(profile.hours), weeks_available: Number(profile.weeks), team_size: profile.team === 'Solo' ? 1 : Number.parseInt(profile.team, 10) || 2, compute: profile.compute === 'Cloud credits' ? 'free_gpu' : profile.compute === 'Paid compute' ? 'paid' : 'laptop', goal: profile.goal === 'Startup' ? 'startup' : profile.goal === 'Course project' ? 'course_project' : 'portfolio', interests: profile.interests.split(',').map(item => item.trim()).filter(Boolean) }
}

function verdictClass(verdict: Verdict) { return verdict === 'GO' ? 'go' : verdict === 'PIVOT' ? 'pivot' : verdict === 'NO-GO' ? 'nogo' : 'evidence' }

export default function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [user, setUser] = useState<ApiUser | null>(() => sessionUser())
  const [signedIn, setSignedIn] = useState(() => Boolean(sessionToken()))
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')
  const [authName, setAuthName] = useState('')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authSkills, setAuthSkills] = useState('')
  const [authInterests, setAuthInterests] = useState('')
  const [theme, setTheme] = useState<'light' | 'dark'>(() => window.localStorage.getItem('gonogo-theme') === 'dark' ? 'dark' : 'light')
  const [authError, setAuthError] = useState('')
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [profile, setProfile] = useState<Profile>(defaultProfile)
  const [ideaText, setIdeaText] = useState('')
  const [audience, setAudience] = useState('')
  const [niche, setNiche] = useState('')
  const [discoveries, setDiscoveries] = useState<MarketCard[]>([])
  const [generatedIdeas, setGeneratedIdeas] = useState<GeneratedCandidate[]>([])
  const [approveIdeaBudget, setApproveIdeaBudget] = useState(false)
  const [recommended, setRecommended] = useState<MarketCard[]>([])
  const [loading, setLoading] = useState(false)
  const [booting, setBooting] = useState(false)
  const [apiMessage, setApiMessage] = useState('')
  const [validationStep, setValidationStep] = useState<'input' | 'running' | 'clarify' | 'result'>('input')
  const [clarifier, setClarifier] = useState('')
  const [runId, setRunId] = useState('')
  const [runEvents, setRunEvents] = useState<ApiEvent[]>([])
  const [activeIdeaId, setActiveIdeaId] = useState('')
  const [compareA, setCompareA] = useState('')
  const [compareB, setCompareB] = useState('')
  const [comparison, setComparison] = useState<[Idea, Idea] | null>(null)
  const [historyQuery, setHistoryQuery] = useState('')
  const [historyFilter, setHistoryFilter] = useState('All verdicts')
  const [approval, setApproval] = useState<Approval | null>(null)
  const [whatIfOpen, setWhatIfOpen] = useState(false)
  const [whatIfMessage, setWhatIfMessage] = useState('')
  const [whatIfChange, setWhatIfChange] = useState('')
  const [applyingWhatIf, setApplyingWhatIf] = useState(false)
  const [challengeOpen, setChallengeOpen] = useState(false)
  const [challengeDimension, setChallengeDimension] = useState('')
  const [challengeClaim, setChallengeClaim] = useState('')
  const [toast, setToast] = useState('')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const activeIdea = ideas.find(idea => idea.id === activeIdeaId)
  const filteredIdeas = useMemo(() => ideas.filter(idea => idea.name.toLowerCase().includes(historyQuery.toLowerCase()) && (historyFilter === 'All verdicts' || idea.verdict === historyFilter)), [ideas, historyQuery, historyFilter])

  useEffect(() => { document.documentElement.dataset.theme = theme; window.localStorage.setItem('gonogo-theme', theme) }, [theme])

  useEffect(() => {
    if (!signedIn || !user) return
    let disposed = false
    setBooting(true); setApiMessage('')
    Promise.all([apiRequest<Record<string, unknown>>('/profile'), apiRequest<JsonRecord[]>('/ideas')]).then(([remoteProfile, records]) => {
      if (disposed) return
      setProfile(parseProfile(remoteProfile))
      if (!Array.isArray(remoteProfile.skills) || remoteProfile.skills.length === 0) setPage('Profile')
      void apiRequest<{ results: JsonRecord[] }>('/market/recommended').then(data => { if (!disposed) setRecommended((data.results || []).map(toMarketCard)) }).catch(() => {})
      const loaded = (Array.isArray(records) ? records : []).map(toIdea)
      setIdeas(loaded)
      if (loaded.length) { setActiveIdeaId(loaded[0].id); setCompareA(loaded[0].id); setCompareB(loaded[1]?.id || loaded[0].id) }
    }).catch(error => {
      if (disposed) return
      if (error.status === 401) { clearSession(); setSignedIn(false); setUser(null); setAuthError('Your session expired. Please sign in again.') }
      else setApiMessage(error instanceof Error ? error.message : 'Could not load your workspace.')
    }).finally(() => { if (!disposed) setBooting(false) })
    return () => { disposed = true }
  }, [signedIn, user])

  function notify(message: string) { setToast(message); window.setTimeout(() => setToast(''), 2800) }
  function go(next: Page) { setPage(next); setMobileNavOpen(false); if (next !== 'Validate') setValidationStep('input') }
  function handleError(error: unknown) {
    const message = error instanceof Error ? error.message : 'The request could not be completed.'
    setApiMessage(message); notify(message)
  }
  function watchRun(id: string) {
    setRunEvents([])
    void streamRunEvents(id, event => {
      setRunEvents(current => [...current.slice(-19), event])
      if (event.type === 'needs_answer') setValidationStep('clarify')
      if (event.type === 'needs_approval' && event.data.validation) setApproval({runId:id,cost:Number(event.data.estimated_usd || 0),reason:String(event.data.reason),validate:true})
      if (event.type === 'done' && event.data.workflow === 'validate') void apiRequest<RunResponse>(`/runs/${encodeURIComponent(id)}`).then(applyRun).catch(handleError)
    }).catch(handleError)
  }
  function applyRun(run: RunResponse) {
    if (run.state === 'needs_approval') { setApproval({runId: run.run_id, cost: run.estimated_usd || 0, reason: 'Extend the validation budget to continue checking evidence.', validate: true}); return }
    if (run.state === 'declined') { setValidationStep('input'); notify('Validation stopped. Partial evidence is saved with the run.'); return }
    if (!run.verdict || !run.idea_id) return
    const idea = toIdea({ idea_id: run.idea_id, version: run.version, body: { name: run.idea, description: run.idea, evidence: run.results || [], run_id: run.run_id }, verdicts: [run.verdict] })
    setIdeas(current => [idea, ...current.filter(item => item.id !== idea.id)])
    setActiveIdeaId(idea.id); setValidationStep('result')
  }

  async function authenticate(event: FormEvent) {
    event.preventDefault(); setAuthError(''); setLoading(true)
    try {
      const path = authMode === 'signup' ? '/auth/register' : '/auth/login'
      const session = await apiRequest<Session>(path, { method: 'POST', auth: false, body: { email: authEmail, password: authPassword, ...(authMode === 'signup' ? { name: authName, skills: authSkills.split(',').map(skill => skill.trim()).filter(Boolean).slice(0, 12), interests: authInterests.split(',').map(interest => interest.trim()).filter(Boolean).slice(0, 12) } : {}) } })
      saveSession(session); setUser(session.user); setSignedIn(true); setPage('Overview'); setAuthPassword('')
    } catch (error) { setAuthError(error instanceof Error ? error.message : 'Sign in failed.') }
    finally { setLoading(false) }
  }

  async function startDiscovery(deepSearch = false) {
    setLoading(true); setApiMessage('')
    try {
      const run = await apiRequest<RunResponse>('/discover', { method: 'POST', body: { niche, limit: 20, deep_search: deepSearch } })
      setRunId(run.run_id); watchRun(run.run_id)
      if (run.state === 'needs_approval') { setApproval({ runId: run.run_id, cost: run.estimated_usd || 0, reason: `Optional deeper search for “${niche || 'all topics'}”.` }); return }
      setDiscoveries((run.results || []).map(toMarketCard))
    } catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function generateIdeas() {
    if (!niche.trim() || !approveIdeaBudget) return
    setLoading(true); setApiMessage('')
    try {
      const result = await apiRequest<{ results: GeneratedCandidate[] }>('/discover/ideas', { method: 'POST', body: { niche: niche.trim(), approve_budget: true } })
      setGeneratedIdeas(result.results || [])
      notify(result.results?.length ? `${result.results.length} evidence-grounded ideas are ready for validation.` : 'No ideas survived the evidence checks for this niche.')
    } catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function startValidation(event: FormEvent) {
    event.preventDefault()
    if (ideaText.trim().length < 8) { notify('Add a little more detail about the idea first.'); return }
    if (ideaText.trim().length > 2000) { notify('Keep the idea under 2,000 characters.'); return }
    setLoading(true); setValidationStep('running'); setApiMessage('')
    try {
      const run = await apiRequest<RunResponse>('/validate', { method: 'POST', body: { idea: ideaText.trim(), audience: audience.trim() || null } })
      setRunId(run.run_id); watchRun(run.run_id)
      if (run.state === 'needs_answer') { setValidationStep('clarify'); setClarifier('') }
      else applyRun(run)
    } catch (error) { setValidationStep('input'); handleError(error) }
    finally { setLoading(false) }
  }

  async function answerClarifier() {
    if (!runId || clarifier.trim().length < 1) return
    setLoading(true); setValidationStep('running')
    try { const run = await apiRequest<RunResponse>(`/runs/${encodeURIComponent(runId)}/answer`, { method: 'POST', body: { answer: clarifier.trim() } }); applyRun(run); const history = await apiRequest<JsonRecord[]>('/ideas'); setIdeas(history.map(toIdea)) }
    catch (error) { setValidationStep('clarify'); handleError(error) }
    finally { setLoading(false) }
  }

  async function decideApproval(decision: boolean) {
    if (!approval) return
    setLoading(true)
    try {
      const run = await apiRequest<RunResponse>(`/runs/${encodeURIComponent(approval.runId)}/approve`, { method: 'POST', body: { decision } })
      if (approval.validate) { setApproval(null); applyRun(run); return }
      if (decision) setDiscoveries((run.results || []).map(toMarketCard))
      setApproval(null); notify(decision ? 'Approval recorded. Results are from the project snapshot.' : 'Deep search declined.')
    } catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function saveMarketIdea(card: MarketCard) {
    if (ideas.some(idea => idea.id === card.id)) { notify('This example is already in your workspace.'); return }
    setLoading(true)
    try {
      await apiRequest('/ideas', { method: 'POST', body: { name: card.name, description: (card.summary || card.problem).slice(0, 4000), audience: card.customer, source: card.source, evidence: [card] } })
      const history = await apiRequest<JsonRecord[]>('/ideas'); setIdeas(history.map(toIdea)); notify('Market example saved to your workspace.')
    } catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function openIdea(idea: Idea) {
    setActiveIdeaId(idea.id); setIdeaText(idea.description); setPage('Validate'); setValidationStep('result'); setRunId(idea.runId || '')
    if (!idea.runId) return
    try {
      const run = await apiRequest<RunResponse>(`/runs/${encodeURIComponent(idea.runId)}`)
      if (run.verdict) applyRun(run)
    } catch { /* History can still render the stored verdict when an event stream has expired. */ }
  }

  async function refreshHistory() {
    setBooting(true)
    try { const rows = await apiRequest<JsonRecord[]>('/ideas'); const loaded = rows.map(toIdea); setIdeas(loaded) }
    catch (error) { handleError(error) }
    finally { setBooting(false) }
  }

  async function loadCompare() {
    if (!compareA || !compareB || compareA === compareB) { setComparison(null); return }
    try {
      const result = await apiRequest<{ a: JsonRecord; b: JsonRecord }>(`/compare?a=${encodeURIComponent(compareA)}&b=${encodeURIComponent(compareB)}`)
      setComparison([toIdea(result.a), toIdea(result.b)])
    } catch (error) { handleError(error); setComparison(null) }
  }

  async function updateProfile(event: FormEvent) {
    event.preventDefault(); if (!user) return
    setLoading(true)
    try { const result = await apiRequest<Record<string, unknown>>('/profile', { method: 'PUT', body: uiProfile(profile, user.id) }); setProfile(parseProfile(result)); const matches = await apiRequest<{ results: JsonRecord[] }>('/market/recommended'); setRecommended((matches.results || []).map(toMarketCard)); notify('Profile saved. Your recommendations are updated.') }
    catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function submitChallenge() {
    if (!activeIdea || !challengeDimension) return
    try { const dimension = Object.entries(dimensionNames).find(([, label]) => label === challengeDimension)?.[0] || challengeDimension; const result = await apiRequest<{ message: string }>(`/ideas/${encodeURIComponent(activeIdea.id)}/challenge`, { method: 'POST', body: { dimension, claim: challengeClaim.trim() || `Please review the ${challengeDimension} assessment for this idea.` } }); notify(result.message); setChallengeOpen(false); setChallengeClaim('') }
    catch (error) { handleError(error) }
  }

  async function requestWhatIf() {
    if (!activeIdea) return
    setWhatIfOpen(true); setWhatIfMessage('Checking whether the current evidence supports a what-if calculation…')
    try { const result = await apiRequest<{ available: boolean; reason?: string; proposal?: { change: string; new_score: number; new_verdict: string } }>(`/ideas/${encodeURIComponent(activeIdea.id)}/whatif`, { method: 'POST', body: { change: null } }); const change = result.proposal?.change || ''; setWhatIfChange(change); setWhatIfMessage(result.available && result.proposal ? `${change} → ${result.proposal.new_verdict} (${result.proposal.new_score}/100)` : result.reason || 'The verdict engine needs evidence-backed scores before it can calculate a what-if version.') }
    catch (error) { setWhatIfMessage(error instanceof Error ? error.message : 'What-if is unavailable.'); }
  }

  async function applyWhatIf() {
    if (!activeIdea || !whatIfChange || applyingWhatIf) return
    setApplyingWhatIf(true)
    try {
      const result = await apiRequest<{ applied: boolean; version: number }>(`/ideas/${encodeURIComponent(activeIdea.id)}/whatif`, { method: 'POST', body: { change: whatIfChange, apply: true } })
      const versions = await apiRequest<JsonRecord[]>(`/ideas/${encodeURIComponent(activeIdea.id)}/versions`)
      const newest = versions.find(row => Number(row.version) === result.version)
      if (!newest) throw new Error('The new version was created, but saved history could not be refreshed.')
      const idea = toIdea(newest)
      setIdeas(current => [idea, ...current.filter(item => !(item.id === idea.id && item.version === idea.version))])
      setActiveIdeaId(idea.id)
      setWhatIfMessage(`Saved version ${idea.version}: ${idea.verdict} (${idea.score ?? '—'}/100). Revalidated against current evidence.`)
      setWhatIfChange('')
      notify(`What-if applied as version ${idea.version}.`)
    } catch (error) { handleError(error) }
    finally { setApplyingWhatIf(false) }
  }

  function signOut() { clearSession(); setSignedIn(false); setUser(null); setIdeas([]); setPage('Overview'); setAuthMode('login'); setAuthPassword(''); setAuthError('') }

  if (!signedIn || !user) return <AuthScreen mode={authMode} setMode={setAuthMode} name={authName} setName={setAuthName} email={authEmail} setEmail={setAuthEmail} password={authPassword} setPassword={setAuthPassword} skills={authSkills} setSkills={setAuthSkills} interests={authInterests} setInterests={setAuthInterests} theme={theme} toggleTheme={() => setTheme(value => value === 'light' ? 'dark' : 'light')} error={authError} loading={loading} onSubmit={authenticate}/>

  return <div className={`app-shell ${sidebarCollapsed ? 'sidebar-collapsed' : ''} ${mobileNavOpen ? 'mobile-nav-open' : ''}`}>
    {mobileNavOpen && <button className="nav-scrim" aria-label="Close sidebar" onClick={() => setMobileNavOpen(false)}/>}<aside className="sidebar"><button className="brand brand-button" onClick={() => go('Overview')}><span className="brand-mark">g<span>·</span></span><span className="brand-name">go / no-go<small>IDEA INTELLIGENCE</small></span></button><button className="sidebar-side-toggle" aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!sidebarCollapsed} onClick={() => setSidebarCollapsed(value => !value)}>{sidebarCollapsed ? ">" : "<"}<span>{sidebarCollapsed ? "Expand" : "Collapse"}</span></button><div className="workspace-label">WORKSPACE <span>⌄</span></div><nav>{navItems.map(item => <button key={item.name} className={`nav-item ${page === item.name ? 'active' : ''}`} onClick={() => go(item.name)}><span className="nav-icon">{item.icon}</span>{item.name}{item.name === 'History' && <span className="nav-count">{ideas.length}</span>}</button>)}</nav><div className="sidebar-bottom"><div className="usage-card"><div className="usage-heading">Market snapshot <span>✓</span></div><div className="usage-meter"><i/></div><p><b>2,297</b> public-source cards</p><button onClick={() => go('Discover')}>Search dataset <span>→</span></button></div><button className={`nav-item ${page === 'Profile' ? 'active' : ''}`} onClick={() => go('Profile')}><span className="nav-icon">⚙</span>Profile & settings</button><button className="user-profile" onClick={() => go('Profile')}><span className="avatar">{user.email.slice(0, 2).toUpperCase()}</span><span><b>{user.email}</b><small>Private workspace</small></span><span className="user-more">···</span></button></div></aside>
    <main className="main-area"><header className="topbar"><div className="breadcrumb"><button className="sidebar-toggle" aria-label="Toggle navigation" aria-expanded={mobileNavOpen} onClick={() => setMobileNavOpen(value => !value)}><span></span><span></span><span></span></button>Workspace <span>/</span> <b>{page}</b></div><div className="top-actions"><span className="status-chip"><i/> Connected to gateway</span><button className="theme-toggle" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={() => setTheme(value => value === 'light' ? 'dark' : 'light')}>{theme === 'light' ? 'Dark mode' : 'Light mode'}</button><button className="header-signout" aria-label="Sign out of account" onClick={signOut}>Sign out</button><button className="icon-button" aria-label="Refresh workspace" onClick={refreshHistory}>↻</button><span className="top-avatar">{user.email.slice(0, 2).toUpperCase()}</span></div></header>
      <div className="page-content">{!booting && !profile.skills.trim() && <div className="skills-prompt"><span>MAKE THIS YOUR WORKSPACE</span><strong>Add your skills to see project examples that fit you.</strong><button onClick={() => go('Profile')}>Set up skills ?</button></div>}{apiMessage && <div className="api-banner" role="alert"><span>Gateway message</span><p>{apiMessage}</p><button onClick={() => setApiMessage('')}>Dismiss</button></div>}{booting && <div className="workspace-loading"><span className="spinner"/> Loading your private workspace…</div>}
        {page === 'Overview' && <><div className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-dot"/> YOUR PROJECT RADAR</div><h1>Welcome back <span className="wave">✳</span></h1><p className="page-subtitle">Your saved ideas and public market signals, in one place.</p></div><button className="button button-primary" onClick={() => go('Discover')}><span>＋</span> Find an idea <span className="button-arrow">↗</span></button></div><section className="hero-card"><div className="hero-copy"><div className="hero-tag"><span/> YOUR NEXT MOVE</div><h2>Big ideas start<br/>with the <em>right signal.</em></h2><p>Search your project's collected market examples,<br className="desktop-only"/> or validate an idea of your own.</p><div className="hero-actions"><button className="button button-lime" onClick={() => go('Discover')}>Explore market data <span>↗</span></button><button className="hero-link" onClick={() => go('Validate')}>Validate my idea <span>→</span></button></div></div><div className="hero-art" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit orbit-three"/><span className="orb-dot dot-a"/><span className="orb-dot dot-b"/><span className="orb-dot dot-c"/><span className="orb-core">✳</span><span className="art-label label-one">PUBLIC DATA <b>2,297</b></span><span className="art-label label-two">HACKER NEWS · CRATES · GEMS</span></div><div className="hero-index">DATA <span>/ SNAPSHOT</span></div></section><section className="stats-grid"><Stat label="Your saved ideas" value={String(ideas.length).padStart(2, '0')} change="Private to your account" icon="✳"/><Stat label="Public-source examples" value="2,297" change="Hacker News, crates.io, RubyGems" icon="⌕"/><Stat label="Latest verdict" value={activeIdea?.score == null ? '—' : String(activeIdea.score)} change={activeIdea?.verdict || 'Run a validation'} icon="↗" accent/></section><section className="section-block"><div className="section-heading"><div><div className="eyebrow">YOUR WORKSPACE</div><h2>Recently saved</h2></div><button className="text-button" onClick={() => go('History')}>View history <span>→</span></button></div><div className="activity-list">{ideas.slice(0, 4).map(idea => <IdeaRow key={`${idea.id}-${idea.version}`} idea={idea} onClick={() => void openIdea(idea)}/>)}</div>{!ideas.length && <div className="empty-state">Your saved ideas will appear here. <button className="text-link" onClick={() => go('Discover')}>Search public examples or validate your own.</button></div>}</section><div className="bottom-note"><span>✳</span> Your account data is private; public examples retain their source links. <button onClick={() => go('Profile')}>Edit profile →</button></div></>}

        {page === 'Discover' && <><PageTitle eyebrow="PUBLIC KNOWLEDGE BASE" title="Explore real project signals." subtitle="Search the committed snapshot collected from Hacker News, crates.io and RubyGems."/><div className="recommendations"><div className="recommendations-head"><div><span className="eyebrow">CURATED FOR YOUR SKILLS</span><h2>Explore what fits you</h2><p>Matched from your saved skills and interests against the project snapshot.</p></div><button className="text-button" onClick={() => go('Profile')}>Edit skills ?</button></div>{recommended.length ? <div className="recommended-grid">{recommended.slice(0, 3).map(card => <MarketCardView key={card.id} card={card} saved={ideas.some(idea => idea.id === card.id)} busy={loading} onSave={() => void saveMarketIdea(card)} onValidate={() => { setIdeaText((card.name + ': ' + (card.summary || card.problem)).slice(0, 2000)); setAudience(card.customer === 'Unspecified' ? '' : card.customer); setValidationStep('input'); setPage('Validate') }}/>)}</div> : <p className="recommendations-empty">Add skills and interests to your profile to receive tailored examples.</p>}</div><div className="discover-form"><label htmlFor="niche">Search ideas, products, and problems</label><div className="input-action"><span>⌕</span><input id="niche" placeholder="e.g. study planner, API, productivity" value={niche} onChange={event => setNiche(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') void startDiscovery() }}/><button className="button button-primary" onClick={() => void startDiscovery()} disabled={loading}>{loading ? 'Searching…' : <>Search snapshot <span>↗</span></>}</button></div><div className="suggestions"><span>Try:</span>{['education', 'developer tools', 'productivity', 'marketplace'].map(topic => <button key={topic} onClick={() => setNiche(topic)}>{topic}</button>)}</div></div><div className="discover-ai-controls"><label><input type="checkbox" checked={approveIdeaBudget} onChange={event => setApproveIdeaBudget(event.target.checked)}/> I approve the configured model-call budget for this run.</label><button className="button button-primary" disabled={loading || !approveIdeaBudget || niche.trim().length < 2} onClick={() => void generateIdeas()}>{loading ? 'Generating…' : 'Generate evidence-grounded ideas'}</button></div>{generatedIdeas.length > 0 && <div className="section-block"><div className="section-heading"><div><div className="eyebrow">M8 · EVIDENCE-GROUNDED DISCOVERY</div><h2>{generatedIdeas.length} ideas survived the evidence review</h2></div></div><div className="idea-cards">{generatedIdeas.map(idea => <article className="discovery-card" key={idea.id}><div className="eyebrow">GAP {idea.gap_id}</div><h3>{idea.title}</h3><p>{idea.description}</p><small>For {idea.target_user} · about {idea.estimated_hours} hours · citations: {idea.evidence_ids.join(', ')}</small><div className="discovery-footer"><button onClick={() => { setIdeaText((idea.title + ': ' + idea.description).slice(0, 2000)); setAudience(idea.target_user); setValidationStep('input'); setPage('Validate') }}>Validate this idea</button></div></article>)}</div></div>}<div className="discover-controls"><span>Public-source results · linked to original pages</span><button className="text-button" onClick={() => void startDiscovery(true)} disabled={loading}>Request deep-search approval →</button></div>{discoveries.length ? <><div className="section-heading result-heading"><div><div className="eyebrow">{niche || 'ALL TOPICS'}</div><h2>{discoveries.length} matching records</h2></div><span className="result-count">Project snapshot · source URLs included</span></div><div className="idea-cards">{discoveries.map(card => <MarketCardView key={card.id} card={card} saved={ideas.some(idea => idea.id === card.id)} busy={loading} onSave={() => void saveMarketIdea(card)} onValidate={() => { setIdeaText((card.name + ': ' + (card.summary || card.problem)).slice(0, 2000)); setAudience(card.customer === 'Unspecified' ? '' : card.customer); setValidationStep('input'); setPage('Validate') }}/>)}</div></> : <div className="empty-state"><b>Search the project snapshot to see source records.</b><p>Results link to their original public pages; the search does not create market-demand scores.</p><button className="button button-quiet" onClick={() => void startDiscovery()} disabled={loading}>Load recent public examples</button></div>}<p className="prototype-note">The snapshot contains public project/package listings, not verified demand or competitor rankings.</p></>}

        {page === 'Validate' && <><PageTitle eyebrow="VALIDATE MODE" title="Test your idea against available evidence." subtitle="The gateway searches your collected snapshot and sends the evaluation to the deterministic verdict engine."/>{validationStep !== 'result' && validationStep !== 'clarify' && <div className="validate-layout"><form className="panel validate-form" onSubmit={startValidation}><div className="panel-heading"><span className="panel-icon">⌕</span><div><h2>Describe the idea</h2><p>Explain the problem, audience, and approach.</p></div></div><label htmlFor="idea">Your idea <span>REQUIRED</span></label><textarea id="idea" minLength={8} maxLength={2000} required placeholder="What are you building? Who is it for, and what problem does it solve?" value={ideaText} onChange={event => setIdeaText(event.target.value)}/><div className="field-row"><label>Who is it for?<input maxLength={300} placeholder="e.g. university students" value={audience} onChange={event => setAudience(event.target.value)}/></label><label>Project goal<select value={profile.goal} onChange={event => setProfile(current => ({ ...current, goal: event.target.value }))}><option>Portfolio</option><option>Startup</option><option>Course project</option></select></label></div><button className="button button-primary run-button" disabled={loading} type="submit">{loading ? <><span className="spinner light"/> Starting run…</> : <>Start validation <span>↗</span></>}</button><p className="privacy-note">✳ Your idea and profile go through the authenticated project gateway.</p></form><section className="panel scope-panel"><div className="eyebrow">HOW THE CHECK WORKS</div><h3>Evidence first.<br/>No invented scores.</h3><div className="scope-item"><span>01</span><div><b>Search the saved snapshot</b><small>Real records with original source URLs</small></div></div><div className="scope-item"><span>02</span><div><b>Answer a clarifier</b><small>Add audience context that changes the gates</small></div></div><div className="scope-item"><span>03</span><div><b>Deterministic verdict engine</b><small>Abstains where scorer evidence is missing</small></div></div></section></div>}{validationStep === 'clarify' && <section className="panel clarify-card"><div className="eyebrow">STEP 2 · CLARIFY THE IDEA</div><h2>One question before the evidence check</h2><p>Answer this so the run can compare examples against your intended users.</p><label htmlFor="clarifier">{runEvents.find(event => event.type === 'needs_answer')?.data.question as string || 'How many hours will the first version take?'}</label><textarea id="clarifier" maxLength={1000} value={clarifier} onChange={event => setClarifier(event.target.value)} placeholder="Estimated hours, or not sure"/><div className="clarify-actions"><button className="button button-quiet" onClick={() => setClarifier('Not sure yet')}>Use “not sure yet”</button><button className="button button-primary" disabled={loading || clarifier.trim().length < 1} onClick={() => void answerClarifier()}>Continue to verdict engine <span>→</span></button></div></section>}{validationStep === 'running' && <LivePanel events={runEvents}/>}{validationStep === 'result' && activeIdea && <><div className="result-toolbar"><button className="text-button" onClick={() => setValidationStep('input')}>← Edit idea</button><span className="prototype-note">Saved version {activeIdea.version}</span></div><VerdictResult idea={activeIdea} onChallenge={() => setChallengeOpen(value => !value)} onWhatIf={() => void requestWhatIf()} challengeOpen={challengeOpen} challengeDimension={challengeDimension} setChallengeDimension={setChallengeDimension} challengeClaim={challengeClaim} setChallengeClaim={setChallengeClaim} onSubmitChallenge={() => void submitChallenge()}/>{whatIfOpen && <div className="panel whatif-panel"><div><span className="eyebrow">WHAT-IF · ENGINE RESULT</span><h3>Evidence-based scenario</h3><p>{whatIfMessage || 'Request a what-if calculation from the verdict engine.'}</p>{whatIfChange && <button className="button button-primary" disabled={applyingWhatIf} onClick={() => void applyWhatIf()}>{applyingWhatIf ? 'Revalidating…' : `Apply change and save version ${activeIdea.version + 1}`}</button>}</div><button className="button button-quiet" onClick={() => setWhatIfOpen(false)}>Close</button></div>}</>}</>}

        {page === 'History' && <><PageTitle eyebrow="PRIVATE WORKSPACE" title="Your saved ideas and versions." subtitle="History is account-scoped and loaded from the project profile service."/><div className="history-toolbar"><div className="input-action compact"><span>⌕</span><input aria-label="Search ideas" placeholder="Search your ideas" value={historyQuery} onChange={event => setHistoryQuery(event.target.value)}/></div><select aria-label="Filter verdict" value={historyFilter} onChange={event => setHistoryFilter(event.target.value)}><option>All verdicts</option><option>GO</option><option>PIVOT</option><option>NO-GO</option><option>INSUFFICIENT EVIDENCE</option></select><span className="result-count">{filteredIdeas.length} ideas</span></div><div className="panel history-table"><div className="table-head"><span>IDEA</span><span>VERDICT</span><span>SCORE</span><span>VERSION</span><span/></div>{filteredIdeas.map(idea => <div className="table-row" key={`${idea.id}-${idea.version}`} onClick={() => void openIdea(idea)}><div className="table-idea"><span className="idea-thumb">{idea.name.slice(0, 1)}</span><span><b>{idea.name}</b><small>{idea.category}</small></span></div><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><b className="table-score">{idea.score ?? '—'}<small>{idea.score == null ? '' : '/100'}</small></b><span className="table-date">v{idea.version}</span><button className="row-more" aria-label={`Open ${idea.name}`}>↗</button></div>)}</div>{!filteredIdeas.length && <div className="empty-state">No saved ideas match this search. Validate an idea or save a market record from Discover.</div>}</>}

        {page === 'Compare' && <><PageTitle eyebrow="SIDE BY SIDE" title="Compare saved versions." subtitle="The profile service returns both ideas; scores remain blank where the engine abstained."/>{ideas.length >= 2 ? <><div className="compare-selectors"><label>IDEA ONE<select value={compareA} onChange={event => setCompareA(event.target.value)}>{ideas.map(idea => <option key={idea.id} value={idea.id}>{idea.name}</option>)}</select></label><span className="versus">VS</span><label>IDEA TWO<select value={compareB} onChange={event => setCompareB(event.target.value)}>{ideas.map(idea => <option key={idea.id} value={idea.id}>{idea.name}</option>)}</select></label></div><button className="button button-primary compare-action" onClick={() => void loadCompare()}>Compare ideas <span>↔</span></button>{comparison && <ComparePanel ideaA={comparison[0]} ideaB={comparison[1]}/>}</> : <div className="empty-state">Save at least two ideas to compare them.</div>}</>}

        {page === 'Profile' && <><PageTitle eyebrow="YOUR ACCOUNT" title="Profile & preferences." subtitle="Your saved profile is used by the verdict engine to calculate student-specific feasibility."/><div className="profile-layout"><form className="panel profile-form" onSubmit={updateProfile}><div className="panel-heading"><span className="avatar large">{user.email.slice(0, 2).toUpperCase()}</span><div><h2>{user.email}</h2><p>Authenticated account · private profile</p></div><button type="submit" className="text-button">Save</button></div><div className="field-row"><label>Skills, comma separated<input value={profile.skills} onChange={event => setProfile(current => ({ ...current, skills: event.target.value }))}/></label><label>Hours per week<input required type="number" min="1" max="80" value={profile.hours} onChange={event => setProfile(current => ({ ...current, hours: event.target.value }))}/></label></div><div className="field-row"><label>Weeks available<input required type="number" min="1" max="52" value={profile.weeks} onChange={event => setProfile(current => ({ ...current, weeks: event.target.value }))}/></label><label>Team size<select value={profile.team} onChange={event => setProfile(current => ({ ...current, team: event.target.value }))}><option>Solo</option><option>2 people</option><option>3 people</option><option>4 people</option><option>5 people</option></select></label></div><label>Compute available<select value={profile.compute} onChange={event => setProfile(current => ({ ...current, compute: event.target.value }))}><option>Laptop</option><option>Cloud credits</option><option>Paid compute</option></select></label><label>Primary goal<select value={profile.goal} onChange={event => setProfile(current => ({ ...current, goal: event.target.value }))}><option>Startup</option><option>Portfolio</option><option>Course project</option></select></label><label>Interests, comma separated<input value={profile.interests} onChange={event => setProfile(current => ({ ...current, interests: event.target.value }))}/></label><button className="button button-primary" type="submit" disabled={loading}>Save profile <span>↗</span></button><button className="signout-button" type="button" onClick={signOut}>Sign out</button></form><aside className="profile-aside"><div className="profile-tip"><span>✳</span><div className="eyebrow">YOUR PROFILE</div><h3>Context changes<br/>the feasibility call.</h3><p>Hours, team size, skills and project goal feed your personalized rules-based evaluation.</p></div><div className="privacy-card"><b>Account & privacy</b><p>Your ideas and profile are scoped to your account. Passwords are hashed by the profile service; the browser stores only an expiring access token.</p></div></aside></div></>}
      </div><footer className="page-footer"><span>GO / NO-GO <i>·</i> PROJECT SNAPSHOT · 2,297 PUBLIC CARDS</span><span>THE VERDICT ENGINE ABSTAINS WHEN EVIDENCE IS MISSING <i>✳</i></span></footer>
    </main>
    {approval && <div className="modal-backdrop" role="presentation"><section className="approval-modal" role="dialog" aria-modal="true" aria-labelledby="approval-title"><button className="modal-close" aria-label="Close approval request" onClick={() => setApproval(null)}>×</button><span className="approval-icon">↗</span><div className="eyebrow">OPTIONAL RESEARCH APPROVAL</div><h2 id="approval-title">{approval.validate ? 'Extend the validation budget?' : 'Approve deeper discovery?'}</h2><p>{approval.reason} The decision is saved with this run.</p><div className="approval-cost"><span>{approval.validate ? 'Additional spending limit' : 'Estimated cost'}</span><b>${approval.cost.toFixed(2)}</b></div><div className="approval-actions"><button className="button button-quiet" disabled={loading} onClick={() => void decideApproval(false)}>Decline</button><button className="button button-primary" disabled={loading} onClick={() => void decideApproval(true)}>Approve <span>↗</span></button></div></section></div>}
    {toast && <div className="toast" role="status">✳ &nbsp;{toast}</div>}
  </div>
}

function AuthScreen({ mode, setMode, name, setName, email, setEmail, password, setPassword, skills, setSkills, interests, setInterests, theme, toggleTheme, error, loading, onSubmit }: { mode: 'login' | 'signup'; setMode: (mode: 'login' | 'signup') => void; name: string; setName: (value: string) => void; email: string; setEmail: (value: string) => void; password: string; setPassword: (value: string) => void; skills: string; setSkills: (value: string) => void; interests: string; setInterests: (value: string) => void; theme: 'light' | 'dark'; toggleTheme: () => void; error: string; loading: boolean; onSubmit: (event: FormEvent) => void }) { return <div className="auth-wrap"><button type="button" className="theme-toggle auth-theme" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={toggleTheme}>{theme === 'light' ? 'Dark mode' : 'Light mode'}</button><form className="panel auth-card" onSubmit={onSubmit}><a className="brand auth-brand" href="#home" onClick={event => event.preventDefault()}><span className="brand-mark">g<span>·</span></span><span className="brand-name">go / no-go<small>IDEA INTELLIGENCE</small></span></a><div className="eyebrow">{mode === 'login' ? 'WELCOME BACK' : 'CREATE YOUR ACCOUNT'}</div><h1>{mode === 'login' ? <>Your next idea<br/>starts here.</> : <>Make room for<br/>your next idea.</>}</h1><p className="auth-intro">{mode === 'login' ? 'Sign in to open your private project workspace.' : 'Create an account to save your profile and idea history.'}</p>{mode === 'signup' && <label>Your name<input required minLength={2} maxLength={80} value={name} onChange={event => setName(event.target.value)} placeholder="Tawassul Akbar "/></label>}{mode === 'signup' && <><label>Your skills, comma separated<input required minLength={2} maxLength={240} value={skills} onChange={event => setSkills(event.target.value)} placeholder="Python, design, research"/></label><label>Interests, comma separated<input maxLength={240} value={interests} onChange={event => setInterests(event.target.value)} placeholder="education, climate, productivity"/></label></>}<label>Email address<input required type="email" maxLength={254} value={email} onChange={event => setEmail(event.target.value)} autoComplete="email"/></label><label>Password<input required minLength={8} maxLength={256} type="password" value={password} onChange={event => setPassword(event.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'}/></label>{error && <p className="auth-error" role="alert">{error}</p>}<button className="button button-primary" type="submit" disabled={loading}>{loading ? 'Connecting…' : mode === 'login' ? 'Sign in' : 'Create account'} <span>↗</span></button><div className="auth-foot">{mode === 'login' ? 'New to Go / No-Go?' : 'Already have an account?'} <button type="button" onClick={() => setMode(mode === 'login' ? 'signup' : 'login')}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></div><small className="auth-demo">Uses the Phase 5 gateway · no demo credentials are prefilled</small></form></div> }
function Stat({ label, value, change, icon, accent = false }: { label: string; value: string; change: string; icon: string; accent?: boolean }) { return <article className={`stat-card ${accent ? 'stat-accent' : ''}`}><div className="stat-top"><span>{label}</span><i>{icon}</i></div><div className="stat-value">{value}</div><div className="stat-change">{change}</div></article> }
function PageTitle({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) { return <div className="page-title"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="page-subtitle">{subtitle}</p></div> }
function IdeaRow({ idea, onClick }: { idea: Idea; onClick: () => void }) { return <button className="activity-row" onClick={onClick}><span className="activity-marker">✳</span><span className="activity-info"><b>{idea.name}</b><small>{idea.category}</small></span><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><span className="activity-score">{idea.score ?? '—'}<small>{idea.score == null ? '' : ' / 100'}</small></span><span className="activity-date">v{idea.version}</span><span className="activity-arrow">↗</span></button> }
function MarketCardView({ card, saved, busy, onSave, onValidate }: { card: MarketCard; saved: boolean; busy: boolean; onSave: () => void; onValidate: () => void }) { return <article className="discovery-card"><div className="discovery-top"><span className="idea-number">{card.source.toUpperCase()}</span><span className="source-date">{card.published_at ? new Date(card.published_at).toLocaleDateString() : 'Date unavailable'}</span></div><div className="eyebrow">{card.niche_tags.length ? card.niche_tags.join(' · ') : card.source}</div><h3>{card.name}</h3><p>{card.summary || card.problem}</p><div className="market-customer">For: {card.customer}</div><div className="discovery-footer"><a className="source-link" href={card.url} target="_blank" rel="noreferrer">Original source ↗</a><button onClick={onValidate}>Validate idea <span>→</span></button><button className="save-idea" disabled={busy || saved} aria-label={saved ? 'Already saved' : `Save ${card.name}`} onClick={onSave}>{saved ? '✓' : '＋'}</button></div></article> }
function LivePanel({ events }: { events: ApiEvent[] }) { return <div className="live-panel"><div className="live-head"><span className="live-pulse"/> LIVE RUN EVENTS <span>SERVER SENT EVENTS</span></div>{events.length ? <div className="live-events">{events.map((event, index) => <p key={`${event.id}-${index}`}><i>{event.type === 'done' ? '✓' : '↻'}</i> {event.type.replaceAll('_', ' ')} <small>{String(event.data.agent || event.data.tool || event.data.verdict || '')}</small></p>)}</div> : <p className="live-empty">Connecting to the gateway event stream…</p>}<div className="live-cost">Run spend <b>shown by event stream</b><span>Reconnect uses Last-Event-ID</span></div></div> }
function abstentionExplanation(idea: Idea): string {
  const missingScores = idea.dimensions.filter(dimension => dimension.abstained)
  if (missingScores.length >= 2) {
    const count = missingScores.length === 6 ? 'All six' : `${missingScores.length} of six`
    const serviceFailed = missingScores.some(dimension => dimension.reason.toLowerCase().includes('scoring service unavailable'))
    const gatesPassed = ['evidence', 'feasibility', 'risk'].every(name => idea.gates[name]?.status === 'pass')
    return `${count} dimension scores are unavailable${serviceFailed ? ' because the scoring service failed' : ''}. ${gatesPassed ? 'Passing the evidence, feasibility, and risk checks does not score those dimensions. ' : ''}A GO or NO-GO verdict needs cited scores; search matches alone cannot provide them.`
  }
  return `${idea.missing.join('; ') || 'Validated scorer outputs are missing.'} This result does not guess a verdict from search matches.`
}
function abstentionNextStep(idea: Idea): string {
  const missingScores = idea.dimensions.filter(dimension => dimension.abstained)
  if (missingScores.length >= 2) {
    return missingScores.some(dimension => dimension.reason.toLowerCase().includes('scoring service unavailable'))
      ? 'Restore the scoring service, then revalidate to generate cited dimension scores.'
      : 'Check the scoring service and revalidate to generate cited scores for at least five of the six dimensions.'
  }
  return idea.missing.length ? idea.missing.join('; ') : 'Review evidence and update profile constraints before relying on this result.'
}
function VerdictResult({ idea, onChallenge, onWhatIf, challengeOpen, challengeDimension, setChallengeDimension, challengeClaim, setChallengeClaim, onSubmitChallenge }: { idea: Idea; onChallenge: () => void; onWhatIf: () => void; challengeOpen: boolean; challengeDimension: string; setChallengeDimension: (value: string) => void; challengeClaim: string; setChallengeClaim: (value: string) => void; onSubmitChallenge: () => void }) {
  return <section className="panel verdict-result"><div className="verdict-top"><div><div className="eyebrow">DETERMINISTIC VERDICT · VERSION {idea.version}</div><h2>{idea.name}</h2><p className="verdict-description">{idea.description}</p></div><div className="verdict-go"><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><strong>{idea.score ?? '—'}<small>{idea.score == null ? '' : '/100'}</small></strong></div></div>
    {idea.verdict === 'INSUFFICIENT EVIDENCE' && <div className="demo-disclaimer"><b>The engine abstained.</b> <span>{abstentionExplanation(idea)}</span></div>}
    <div className="verdict-summary"><div><span>CONFIDENCE</span><b>{Math.round(idea.confidence * 100)}%</b></div><p>{idea.stability} · M11 verdict engine · {idea.sourceCount} matching public records attached to this idea.</p><span className={`verdict-pill ${idea.stability === 'STABLE' ? 'go' : 'pivot'}`}>{idea.stability}</span></div>
    <div className="verdict-gates">{[['evidence','Evidence coverage'],['feasibility','Feasibility'],['risk','Risk check'],['duplicate','Duplicate check']].map(([key, label]) => { const gate = idea.gates[key]; return <div className="gate-row" key={key}><span className="gate-check">{gate?.status === 'pass' ? '✓' : '!'}</span><b>{label}</b><strong className={gate?.status === 'pass' ? '' : 'gate-review'}>{gate?.status?.toUpperCase() || 'NOT RUN'}</strong><small>{gate?.reason || 'No engine result provided.'}</small></div> })}</div>
    <div className="score-section"><div className="score-section-title"><div><div className="eyebrow">SCORES & EVIDENCE</div><h3>Six dimensions from the scoring service</h3></div><span>WEIGHTS · {Object.keys(idea.weights).length ? 'PROFILE GOAL' : 'NOT RETURNED'}</span></div>{idea.dimensions.length ? idea.dimensions.map(dimension => <div className="score-row" key={dimension.name}><span>{dimension.name}</span><div className="score-track"><i style={{ width: `${dimension.score * 20}%` }}/></div><b>{dimension.abstained ? '—' : dimension.score.toFixed(1)}</b><small>{dimension.reason}{idea.weights[Object.keys(dimensionNames).find(key => dimensionNames[key] === dimension.name) || ''] != null ? ` · weight ${idea.weights[Object.keys(dimensionNames).find(key => dimensionNames[key] === dimension.name) || '']}%` : ''}<EvidenceLinks ids={dimension.evidenceIds} cards={idea.evidence}/></small></div>) : <p className="evidence-empty">No dimension scores were stored for this version.</p>}</div>
    {idea.evidence.length > 0 && <div className="evidence-section"><div><div className="eyebrow">RELATED PUBLIC RECORDS</div><p>Matched records from the committed snapshot. A match is not proof of market demand.</p></div><div className="evidence-links">{idea.evidence.slice(0, 6).map(card => <a key={card.id || card.url} href={card.url} target="_blank" rel="noreferrer">{card.source}: {card.name} ↗</a>)}</div></div>}
    <div className="verdict-bottom"><div><span>WHAT WOULD CHANGE THIS RESULT</span><p>{abstentionNextStep(idea)}</p></div><div><button className="button button-quiet" onClick={onChallenge}>Challenge a claim</button><button className="button button-primary" onClick={onWhatIf}>What-if analysis <span>↗</span></button></div></div>
    {challengeOpen && <div className="challenge-panel"><div><div className="eyebrow">CHALLENGE A CLAIM</div><p>M12 checks your claim against cited evidence. Evidence-backed challenges are recalculated by M11.</p></div><select aria-label="Dimension to challenge" value={challengeDimension} onChange={event => setChallengeDimension(event.target.value)}><option value="">Choose a dimension</option>{idea.dimensions.map(dimension => <option key={dimension.name}>{dimension.name}</option>)}</select><input aria-label="Claim to challenge" value={challengeClaim} onChange={event => setChallengeClaim(event.target.value)} placeholder="Which statement should be checked?"/><button className="button button-quiet" onClick={onSubmitChallenge} disabled={!challengeDimension}>Submit challenge</button></div>}
  </section>
}
function EvidenceLinks({ ids, cards }: { ids: string[]; cards: MarketCard[] }) { const linked = cards.filter(card => ids.some(id => id.startsWith(card.id))); return linked.length ? <span className="inline-evidence">{linked.map(card => <a key={card.id} href={card.url} target="_blank" rel="noreferrer">{card.source} ↗</a>)}</span> : null }
function ComparePanel({ ideaA, ideaB }: { ideaA: Idea; ideaB: Idea }) { const dimensions = [...new Set([...ideaA.dimensions.map(d => d.name), ...ideaB.dimensions.map(d => d.name)])]; return <section className="panel compare-panel"><div className="compare-head"><div/><div><span className="eyebrow">IDEA ONE</span><h3>{ideaA.name}</h3><span className={`verdict-pill ${verdictClass(ideaA.verdict)}`}>{ideaA.verdict} · {ideaA.score ?? '—'}</span></div><div><span className="eyebrow">IDEA TWO</span><h3>{ideaB.name}</h3><span className={`verdict-pill ${verdictClass(ideaB.verdict)}`}>{ideaB.verdict} · {ideaB.score ?? '—'}</span></div></div>{dimensions.map(name => { const a = ideaA.dimensions.find(d => d.name === name); const b = ideaB.dimensions.find(d => d.name === name); return <div className="compare-row" key={name}><span>{name}</span><CompareScore value={a}/><CompareScore value={b} muted/></div> })}<div className="compare-insight"><span>✳</span><p>Scores and outcomes are returned by the stored verdict records. Abstained dimensions remain blank.</p></div></section> }
function CompareScore({ value, muted = false }: { value?: Dimension; muted?: boolean }) { return <div className="compare-score"><div className={`score-track ${muted ? 'muted' : ''}`}><i style={{ width: `${value && !value.abstained ? value.score * 20 : 0}%` }}/></div><b>{value && !value.abstained ? value.score.toFixed(1) : '—'}</b></div> }
