import { lazy, Suspense, useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { AnimatePresence, LazyMotion, MotionConfig, m } from 'motion/react'
import { ArrowLeft, ArrowRight, ArrowUpRight, Check, ChevronDown, ChevronLeft, ChevronRight, Compass, GitCompareArrows, History as HistoryIcon, LayoutDashboard, LogOut, Menu, Moon, Plus, RefreshCw, Search, Settings, ShieldCheck, Sparkles, Sun, X } from 'lucide-react'
import * as DropdownMenu from '@radix-ui/react-dropdown-menu'
import * as Dialog from '@radix-ui/react-dialog'
import * as RadixSelect from '@radix-ui/react-select'
import { Toaster, toast as sonnerToast } from 'sonner'
import { Badge, Card, EmptyState, PageHeader, Select, SidebarItem, Skeleton, Table } from './ui'
import AuthScreen from './AuthScreen'
import AppearanceSettings, { type ThemePreference } from './AppearanceSettings'
import IdeaGenerationControls from './IdeaGenerationControls'
import { ReducedMotionContext, useAppReducedMotion } from './appearance'
import { itemMotion, listMotion, pageMotion } from './motion'
const VerdictResult = lazy(() => import('./ResultViews').then(module => ({ default: module.VerdictResult })))
const ComparePanel = lazy(() => import('./ResultViews').then(module => ({ default: module.ComparePanel })))
import { apiRequest, clearSession, saveSession, sessionToken, sessionUser, streamRunEvents, type ApiEvent, type ApiUser, type Session } from './api'

type Page = 'Overview' | 'Discover' | 'Validate' | 'History' | 'Compare' | 'Profile'
type Verdict = 'GO' | 'PIVOT' | 'NO-GO' | 'INSUFFICIENT EVIDENCE'
export type Dimension = { name: string; score: number; confidence?: number; reason: string; evidenceIds: string[]; abstained: boolean }
type Gate = { status: 'pass' | 'fail'; reason: string; detail?: Record<string, unknown> }
export type MarketCard = { id: string; name: string; summary: string; problem: string; customer: string; niche_tags: string[]; source: string; url: string; published_at: string | null }
export type Idea = { id: string; name: string; category: string; description: string; verdict: Verdict; score: number | null; date: string; dimensions: Dimension[]; version: number; sourceCount: number; confidence: number; stability: 'STABLE' | 'BORDERLINE'; weights: Record<string, number>; gates: Record<string, Gate>; missing: string[]; evidence: MarketCard[]; runId?: string }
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
const navItems = [{ name: 'Overview', icon: LayoutDashboard }, { name: 'Discover', icon: Compass }, { name: 'Validate', icon: Sparkles }, { name: 'History', icon: HistoryIcon }, { name: 'Compare', icon: GitCompareArrows }] as const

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
function isSavedMarketCard(card: MarketCard, ideas: Idea[]) { return ideas.some(idea => idea.evidence.some(evidence => evidence.id === card.id)) }

const loadMotionFeatures = () => import('./motionFeatures').then(module => module.default)
export default function App() {
  const [reduceAnimations, setReduceAnimations] = useState(() => window.localStorage.getItem('gonogo-reduce-motion') === 'true')
  useEffect(() => {
    document.documentElement.dataset.motion = reduceAnimations ? 'reduce' : 'full'
    window.localStorage.setItem('gonogo-reduce-motion', String(reduceAnimations))
  }, [reduceAnimations])
  return <ReducedMotionContext.Provider value={reduceAnimations}><MotionConfig reducedMotion={reduceAnimations ? 'always' : 'user'}><LazyMotion features={loadMotionFeatures}><AppContent reduceAnimations={reduceAnimations} setReduceAnimations={setReduceAnimations}/></LazyMotion></MotionConfig></ReducedMotionContext.Provider>
}
function AppContent({ reduceAnimations, setReduceAnimations }: { reduceAnimations: boolean; setReduceAnimations: (value: boolean) => void }) {
  const [page, setPage] = useState<Page>('Overview')
  const [user, setUser] = useState<ApiUser | null>(() => sessionUser())
  const [signedIn, setSignedIn] = useState(() => Boolean(sessionToken()))
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')
  const [authName, setAuthName] = useState('')
  const [authEmail, setAuthEmail] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authSkills, setAuthSkills] = useState('')
  const [authInterests, setAuthInterests] = useState('')
  const [themePreference, setThemePreference] = useState<ThemePreference>(() => {
    const saved = window.localStorage.getItem('gonogo-theme')
    return saved === 'dark' || saved === 'system' ? saved : 'light'
  })
  const [systemDark, setSystemDark] = useState(() => window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false)
  const theme = themePreference === 'system' ? (systemDark ? 'dark' : 'light') : themePreference
  const [authError, setAuthError] = useState('')
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [profile, setProfile] = useState<Profile>(defaultProfile)
  const [savedProfile, setSavedProfile] = useState<Profile>(defaultProfile)
  const [ideaText, setIdeaText] = useState('')
  const [audience, setAudience] = useState('')
  const [niche, setNiche] = useState('')
  const [generationNiche, setGenerationNiche] = useState('')
  const [discoveries, setDiscoveries] = useState<MarketCard[]>([])
  const [generatedIdeas, setGeneratedIdeas] = useState<GeneratedCandidate[]>([])
  const [approveIdeaBudget, setApproveIdeaBudget] = useState(false)
  const [recommended, setRecommended] = useState<MarketCard[]>([])
  const [loading, setLoading] = useState(false)
  const [booting, setBooting] = useState(false)
  const [apiMessage, setApiMessage] = useState('')
  const [gatewayConnected, setGatewayConnected] = useState(true)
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
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [accountOpen, setAccountOpen] = useState(false)
  const reducedMotion = useAppReducedMotion()
  const profileDirty = JSON.stringify(profile) !== JSON.stringify(savedProfile)

  const activeIdea = ideas.find(idea => idea.id === activeIdeaId)
  const filteredIdeas = useMemo(() => ideas.filter(idea => idea.name.toLowerCase().includes(historyQuery.toLowerCase()) && (historyFilter === 'All verdicts' || idea.verdict === historyFilter)), [ideas, historyQuery, historyFilter])

  useEffect(() => { document.documentElement.dataset.theme = theme; window.localStorage.setItem('gonogo-theme', themePreference) }, [theme, themePreference])
  useEffect(() => {
    if (!window.matchMedia) return
    const query = window.matchMedia('(prefers-color-scheme: dark)')
    const update = () => setSystemDark(query.matches)
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])

  useEffect(() => {
    if (!signedIn || !user) return
    let disposed = false
    setBooting(true); setApiMessage('')
    Promise.all([apiRequest<Record<string, unknown>>('/profile'), apiRequest<JsonRecord[]>('/ideas')]).then(([remoteProfile, records]) => {
      if (disposed) return
      setGatewayConnected(true)
      setProfile(parseProfile(remoteProfile)); setSavedProfile(parseProfile(remoteProfile))
      if (!Array.isArray(remoteProfile.skills) || remoteProfile.skills.length === 0) setPage('Profile')
      void apiRequest<{ results: JsonRecord[] }>('/market/recommended').then(data => { if (!disposed) setRecommended((data.results || []).map(toMarketCard)) }).catch(() => {})
      const loaded = (Array.isArray(records) ? records : []).map(toIdea)
      setIdeas(loaded)
      if (loaded.length) { setActiveIdeaId(loaded[0].id); setCompareA(loaded[0].id); setCompareB(loaded[1]?.id || loaded[0].id) }
    }).catch(error => {
      if (disposed) return
      setGatewayConnected(false)
      if (error.status === 401) { clearSession(); setSignedIn(false); setUser(null); setAuthError('Your session expired. Please sign in again.') }
      else setApiMessage(error instanceof Error ? error.message : 'Could not load your workspace.')
    }).finally(() => { if (!disposed) setBooting(false) })
    return () => { disposed = true }
  }, [signedIn, user])

  const mountedRef = useRef(true)
  const pollTimerRef = useRef<number | null>(null)
  const pollTokenRef = useRef(0)

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      pollTokenRef.current += 1
      if (pollTimerRef.current !== null) window.clearTimeout(pollTimerRef.current)
    }
  }, [])

  function notify(message: string) { sonnerToast(message) }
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
    if (!generationNiche || !approveIdeaBudget) return
    setLoading(true); setApiMessage('')
    try {
      const result = await apiRequest<{ results: GeneratedCandidate[] }>('/discover/ideas', { method: 'POST', body: { niche: generationNiche, approve_budget: true } })
      setGeneratedIdeas(result.results || [])
      notify(result.results?.length ? `${result.results.length} evidence-grounded ideas are ready for validation.` : 'No ideas survived the evidence checks for this niche.')
    } catch (error) { handleError(error) }
    finally { setLoading(false) }
  }

  async function startValidation(event: FormEvent) {
    event.preventDefault()
    if (ideaText.trim().length < 8) { notify('Add a little more detail about the idea first.'); return }
    if (ideaText.trim().length > 2000) { notify('Keep the idea under 2,000 characters.'); return }
    setLoading(true); setValidationStep('running'); setRunEvents([]); setApiMessage('')
    try {
      const run = await apiRequest<RunResponse>('/validate', { method: 'POST', body: { idea: ideaText.trim(), audience: audience.trim() || null } })
      setRunId(run.run_id); watchRun(run.run_id)
      if (run.state === 'needs_answer') { setValidationStep('clarify'); setClarifier('') }
      else applyRun(run)
    } catch (error) { setValidationStep('input'); handleError(error) }
    finally { setLoading(false) }
  }

  function pollRunUntilDone(id: string) {
    pollTokenRef.current += 1
    const token = pollTokenRef.current
    if (pollTimerRef.current !== null) window.clearTimeout(pollTimerRef.current)
    let attempt = 0
    const step = () => {
      if (!mountedRef.current || pollTokenRef.current !== token || attempt >= 90) return
      attempt += 1
      pollTimerRef.current = window.setTimeout(() => {
        if (!mountedRef.current || pollTokenRef.current !== token) return
        void apiRequest<RunResponse>(`/runs/${encodeURIComponent(id)}`).then(async latest => {
          if (!mountedRef.current || pollTokenRef.current !== token) return
          if (latest.verdict || latest.state === 'done' || latest.state === 'needs_approval' || latest.state === 'declined') {
            applyRun(latest)
            const history = await apiRequest<JsonRecord[]>('/ideas')
            if (mountedRef.current) setIdeas(history.map(toIdea))
            return
          }
          step()
        }).catch(() => { step() })
      }, 4000)
    }
    step()
  }

  async function answerClarifier() {
    if (!runId || clarifier.trim().length < 1) return
    setLoading(true); setValidationStep('running')
    try { const run = await apiRequest<RunResponse>(`/runs/${encodeURIComponent(runId)}/answer`, { method: 'POST', body: { answer: clarifier.trim() } }); applyRun(run); const history = await apiRequest<JsonRecord[]>('/ideas'); setIdeas(history.map(toIdea)) }
    catch (error) {
      const current = await apiRequest<RunResponse>(`/runs/${encodeURIComponent(runId)}`).catch(() => null)
      if (current?.state === 'running') { notify('Validation is still running in the background; updating automatically.'); pollRunUntilDone(runId) }
      else if (current?.verdict) { applyRun(current) }
      else { setValidationStep('clarify'); handleError(error) }
    }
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
    if (isSavedMarketCard(card, ideas)) { notify('This example is already in your workspace.'); return }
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
      else if (run.state === 'running') { setValidationStep('running'); watchRun(idea.runId); pollRunUntilDone(idea.runId) }
    } catch { /* History can still render the stored verdict when an event stream has expired. */ }
  }

  async function refreshHistory() {
    setBooting(true)
    try { const rows = await apiRequest<JsonRecord[]>('/ideas'); const loaded = rows.map(toIdea); setIdeas(loaded); setGatewayConnected(true) }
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
    try { const result = await apiRequest<Record<string, unknown>>('/profile', { method: 'PUT', body: uiProfile(profile, user.id) }); setProfile(parseProfile(result)); setSavedProfile(parseProfile(result)); const matches = await apiRequest<{ results: JsonRecord[] }>('/market/recommended'); setRecommended((matches.results || []).map(toMarketCard)); notify('Profile saved. Your recommendations are updated.') }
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

  if (!signedIn || !user) return <AuthScreen mode={authMode} setMode={setAuthMode} name={authName} setName={setAuthName} email={authEmail} setEmail={setAuthEmail} password={authPassword} setPassword={setAuthPassword} skills={authSkills} setSkills={setAuthSkills} interests={authInterests} setInterests={setAuthInterests} theme={theme} toggleTheme={() => setThemePreference(value => value === 'light' ? 'dark' : 'light')} error={authError} loading={loading} onSubmit={authenticate}/>

  return <div className={`app-shell ${sidebarCollapsed ? 'sidebar-collapsed' : ''} ${mobileNavOpen ? 'mobile-nav-open' : ''}`}>
    {mobileNavOpen && <button className="nav-scrim" aria-label="Close sidebar" onClick={() => setMobileNavOpen(false)}/>}
    <aside className="sidebar" aria-label="Workspace navigation">
      <button className="brand brand-button" onClick={() => go('Overview')}><span className="brand-mark">g</span><span className="brand-name">go / no-go<small>EVIDENCE ENGINE</small></span></button>
      <button className="sidebar-side-toggle" aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={!sidebarCollapsed} onClick={() => setSidebarCollapsed(value => !value)}>{sidebarCollapsed ? <ChevronRight size={17}/> : <ChevronLeft size={17}/>}<span>{sidebarCollapsed ? 'Expand' : 'Collapse'}</span></button>
      <div className="workspace-label">WORKSPACE</div>
      <nav>{navItems.map(item => { const Icon = item.icon; return <SidebarItem key={item.name} title={item.name} active={page === item.name} onClick={() => go(item.name)}><span className="nav-icon"><Icon size={19}/></span><span className="nav-label">{item.name}</span>{item.name === 'History' && <span className="nav-count">{ideas.length}</span>}</SidebarItem> })}</nav>
      <div className="sidebar-bottom"><div className="usage-card"><div className="usage-heading">Market snapshot <Check size={14}/></div><p><b>2,354</b> public-source cards</p><button onClick={() => go('Discover')}>Search dataset <ArrowRight size={14}/></button></div>
        <SidebarItem title="Profile & settings" active={page === 'Profile'} onClick={() => go('Profile')}><span className="nav-icon"><Settings size={19}/></span><span className="nav-label">Profile & settings</span></SidebarItem>
        <div className="user-profile" title={user.email}><span className="avatar">{user.email.slice(0, 2).toUpperCase()}</span><span className="user-email"><b>{user.email}</b><small>Private workspace</small></span></div>
      </div>
    </aside>
    <main className="main-area"><header className="topbar"><div className="breadcrumb"><button className="sidebar-toggle" aria-label="Toggle navigation" aria-expanded={mobileNavOpen} onClick={() => setMobileNavOpen(value => !value)}><Menu size={20}/></button>Workspace <span>/</span> <b>{page}</b></div><div className="top-actions"><span className={`status-chip ${gatewayConnected ? '' : 'offline'}`}><i/> {gatewayConnected ? 'Connected to gateway' : 'Gateway unavailable'}</span><button className="theme-toggle" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} title={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={() => setThemePreference(value => value === 'light' ? 'dark' : 'light')}>{theme === 'light' ? <Moon/> : <Sun/>}</button><button className="icon-button" aria-label="Refresh workspace" title="Refresh workspace" onClick={refreshHistory}><RefreshCw size={18}/></button><DropdownMenu.Root open={accountOpen} onOpenChange={setAccountOpen}><DropdownMenu.Trigger className="avatar-menu" aria-label="Account menu" onClick={() => setAccountOpen(true)}><span className="top-avatar">{user.email.slice(0, 2).toUpperCase()}</span><ChevronDown size={15}/></DropdownMenu.Trigger><DropdownMenu.Portal><DropdownMenu.Content className="account-menu" sideOffset={8} align="end"><DropdownMenu.Item asChild><button onClick={() => go('Profile')}><Settings size={16}/> Profile & settings</button></DropdownMenu.Item><DropdownMenu.Item asChild><button onClick={signOut}><LogOut size={16}/> Sign out</button></DropdownMenu.Item></DropdownMenu.Content></DropdownMenu.Portal></DropdownMenu.Root></div></header>
      <div className="page-content">{!booting && !profile.skills.trim() && <div className="skills-prompt"><span>MAKE THIS YOUR WORKSPACE</span><strong>Add your skills to see project examples that fit you.</strong><button onClick={() => go('Profile')}>Set up skills <ArrowRight size={16}/></button></div>}{apiMessage && <div className="api-banner" role="alert"><span>Gateway message</span><p>{apiMessage}</p><button onClick={() => setApiMessage('')}>Dismiss</button></div>}{booting && <div className="workspace-loading" role="status"><Skeleton className="skeleton-card"/> Loading your private workspace…</div>}
        <AnimatePresence mode="sync"><m.div key={page} {...(reducedMotion ? { initial: false } : pageMotion)}>
        {page === 'Overview' && <><div className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-dot"/> DECISION WORKSPACE</div><h1>Welcome back <span className="wave"><Sparkles size={16}/></span></h1><p className="page-subtitle">Your saved ideas and public market signals, in one place.</p></div><button className="button button-primary" onClick={() => go('Discover')}><span><Plus size={16}/></span> Find an idea <span className="button-arrow"><ArrowUpRight size={16}/></span></button></div><section className="hero-card" onPointerMove={event => { if (reducedMotion) return; const bounds = event.currentTarget.getBoundingClientRect(); event.currentTarget.style.setProperty("--parallax-x", `${((event.clientX - bounds.left) / bounds.width - .5) * 14}px`); event.currentTarget.style.setProperty("--parallax-y", `${((event.clientY - bounds.top) / bounds.height - .5) * 14}px`) }} onPointerLeave={event => { event.currentTarget.style.setProperty("--parallax-x", "0px"); event.currentTarget.style.setProperty("--parallax-y", "0px") }}><div className="hero-copy"><div className="hero-tag"><span/> YOUR NEXT MOVE</div><h2>Make the call.<br/><em>Show the evidence.</em></h2><p>Trace public sources through the decision gates,<br className="desktop-only"/> or test an idea against your own constraints.</p><div className="hero-actions"><button className="button button-lime" onClick={() => go('Discover')}>Explore market data <span><ArrowUpRight size={16}/></span></button><button className="hero-link" onClick={() => go('Validate')}>Validate my idea <span><ArrowRight size={16}/></span></button></div></div><div className="hero-art" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit orbit-three"/><span className="orb-dot dot-a"/><span className="orb-dot dot-b"/><span className="orb-dot dot-c"/><span className="orb-core"><Sparkles size={16}/></span><span className="art-label label-one">PUBLIC DATA <b>2,354</b></span><span className="art-label label-two">HACKER NEWS · CRATES · GEMS · GITHUB</span></div><div className="hero-index">DATA <span>/ SNAPSHOT</span></div></section><m.section className="stats-grid" variants={reducedMotion ? undefined : listMotion} initial={reducedMotion ? false : "hidden"} animate={reducedMotion ? undefined : "show"}><Stat label="Your saved ideas" value={String(ideas.length).padStart(2, '0')} change="Private to your account" icon={<Sparkles size={18}/>}/><Stat label="Public-source examples" value="2,354" change="Hacker News, crates.io, RubyGems, GitHub" icon={<Search size={18}/>}/><Stat label="Latest verdict" value={activeIdea?.score == null ? 'Not scored' : String(activeIdea.score)} change={activeIdea?.verdict || 'Run a validation to see a verdict'} icon={<ArrowUpRight size={18}/>} accent/></m.section><section className="section-block"><div className="section-heading"><div><div className="eyebrow">THE RECORD</div><h2>Recent decisions</h2></div><button className="text-button" onClick={() => go('History')}>View history <span><ArrowRight size={16}/></span></button></div><m.div className="activity-list" variants={reducedMotion ? undefined : listMotion} initial={reducedMotion ? false : "hidden"} animate={reducedMotion ? undefined : "show"}>{ideas.slice(0, 4).map(idea => <IdeaRow key={`${idea.id}-${idea.version}`} idea={idea} onClick={() => void openIdea(idea)}/>)}</m.div>{!ideas.length && <div className="empty-state">Your saved ideas will appear here. <button className="text-link" onClick={() => go('Discover')}>Search public examples or validate your own.</button></div>}</section><div className="bottom-note"><span><Sparkles size={16}/></span> Your account data is private; public examples retain their source links. <button onClick={() => go('Profile')}>Edit profile <ArrowRight size={16}/></button></div></>}

        {page === 'Discover' && <><PageTitle eyebrow="PUBLIC KNOWLEDGE BASE" title="Explore real project signals." subtitle="Search the committed snapshot collected from Hacker News, crates.io and RubyGems."/><div className="recommendations"><div className="recommendations-head"><div><span className="eyebrow">CURATED FOR YOUR SKILLS</span><h2>Explore what fits you</h2><p>Matched from your saved skills and interests against the project snapshot.</p></div><button className="text-button" onClick={() => go('Profile')}>Edit skills <ArrowRight size={16}/></button></div>{recommended.length ? <div className="recommended-grid">{recommended.slice(0, 3).map(card => <MarketCardView key={card.id} card={card} saved={isSavedMarketCard(card, ideas)} busy={loading} onSave={() => void saveMarketIdea(card)} onValidate={() => { setIdeaText((card.name + ': ' + (card.summary || card.problem)).slice(0, 2000)); setAudience(card.customer === 'Unspecified' ? '' : card.customer); setValidationStep('input'); setPage('Validate') }}/>)}</div> : <p className="recommendations-empty">Add skills and interests to your profile to receive tailored examples.</p>}</div><div className="discover-form"><label htmlFor="niche">Search ideas, products, and problems</label><div className="input-action"><span><Search size={18}/></span><input id="niche" placeholder="e.g. study planner, API, productivity" value={niche} onChange={event => setNiche(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') void startDiscovery() }}/><button className="button button-primary" onClick={() => void startDiscovery()} disabled={loading}>{loading ? 'Searching…' : <>Search snapshot <span><ArrowUpRight size={16}/></span></>}</button></div><div className="suggestions"><span>Try:</span>{['education', 'developer tools', 'productivity', 'marketplace'].map(topic => <button key={topic} onClick={() => setNiche(topic)}>{topic}</button>)}</div></div><IdeaGenerationControls niche={generationNiche} setNiche={setGenerationNiche} approved={approveIdeaBudget} setApproved={setApproveIdeaBudget} loading={loading} onGenerate={() => void generateIdeas()}/>{generatedIdeas.length > 0 && <div className="section-block"><div className="section-heading"><div><div className="eyebrow">M8 · EVIDENCE-GROUNDED DISCOVERY</div><h2>{generatedIdeas.length} ideas survived the evidence review</h2></div></div><div className="idea-cards">{generatedIdeas.map(idea => <article className="discovery-card" key={idea.id}><div className="eyebrow">GAP {idea.gap_id}</div><h3>{idea.title}</h3><p>{idea.description}</p><small>For {idea.target_user} · about {idea.estimated_hours} hours · citations: {idea.evidence_ids.join(', ')}</small><div className="discovery-footer"><button onClick={() => { setIdeaText((idea.title + ': ' + idea.description).slice(0, 2000)); setAudience(idea.target_user); setValidationStep('input'); setPage('Validate') }}>Validate this idea</button></div></article>)}</div></div>}<div className="discover-controls"><span>Public-source results · linked to original pages</span><button className="text-button" onClick={() => void startDiscovery(true)} disabled={loading}>Request deep-search approval <ArrowRight size={16}/></button></div>{discoveries.length ? <><div className="section-heading result-heading"><div><div className="eyebrow">{niche || 'ALL TOPICS'}</div><h2>{discoveries.length} matching records</h2></div><span className="result-count">Project snapshot · source URLs included</span></div><m.div className="idea-cards" variants={reducedMotion ? undefined : listMotion} initial={reducedMotion ? false : "hidden"} animate={reducedMotion ? undefined : "show"}>{discoveries.map(card => <MarketCardView key={card.id} card={card} saved={isSavedMarketCard(card, ideas)} busy={loading} onSave={() => void saveMarketIdea(card)} onValidate={() => { setIdeaText((card.name + ': ' + (card.summary || card.problem)).slice(0, 2000)); setAudience(card.customer === 'Unspecified' ? '' : card.customer); setValidationStep('input'); setPage('Validate') }}/>)}</m.div></> : <div className="empty-state"><b>Search the project snapshot to see source records.</b><p>Results link to their original public pages; the search does not create market-demand scores.</p><button className="button button-quiet" onClick={() => void startDiscovery()} disabled={loading}>Load recent public examples</button></div>}<p className="prototype-note">The snapshot contains public project/package listings, not verified demand or competitor rankings.</p></>}

        {page === 'Validate' && <><PageTitle eyebrow="VALIDATE MODE" title="Test your idea against available evidence." subtitle="The gateway searches your collected snapshot and sends the evaluation to the deterministic verdict engine."/><div className="stepper" aria-label="Validation progress">{['Describe idea', 'Clarify', 'Verdict'].map((label, index) => { const current = validationStep === 'result' ? 2 : validationStep === 'clarify' || (validationStep === 'running' && runEvents.some(event => event.type === 'needs_answer')) ? 1 : 0; return <div key={label} className={`step ${index === current ? 'active' : index < current ? 'done' : ''}`} aria-current={index === current ? 'step' : undefined}><span>{index < current ? <Check size={16}/> : index + 1}</span><small>{label}</small></div> })}</div>{validationStep !== 'result' && validationStep !== 'clarify' && <div className="validate-layout"><form className="panel validate-form" onSubmit={startValidation}><div className="panel-heading"><span className="panel-icon"><Search size={16}/></span><div><h2>Describe the idea</h2><p>Explain the problem, audience, and approach.</p></div></div><label htmlFor="idea">Your idea <span>REQUIRED</span></label><textarea id="idea" minLength={8} maxLength={2000} required placeholder="What are you building? Who is it for, and what problem does it solve?" value={ideaText} onChange={event => setIdeaText(event.target.value)}/><small className="character-guidance">{ideaText.length} / 2,000 characters · include the problem, audience and approach</small><div className="field-row"><label>Who is it for?<input maxLength={300} placeholder="e.g. university students" value={audience} onChange={event => setAudience(event.target.value)}/></label><label>Project goal<Select label="Project goal" value={profile.goal} onValueChange={goal => setProfile(current => ({ ...current, goal }))} options={["Portfolio", "Startup", "Course project"]}/></label></div><button className="button button-primary run-button" disabled={loading} type="submit">{loading ? <><span className="spinner light"/> Starting run…</> : <>Start validation <span><ArrowUpRight size={16}/></span></>}</button><p className="privacy-note"><ShieldCheck size={14}/> Your idea and profile go through the authenticated project gateway.</p></form><Card className="scope-panel"><div className="eyebrow">HOW THE CHECK WORKS</div><h3>Evidence first.<br/>No invented scores.</h3><div className="scope-item"><span>01</span><div><b>Search the saved snapshot</b><small>Real records with original source URLs</small></div></div><div className="scope-item"><span>02</span><div><b>Answer a clarifier</b><small>Add audience context that changes the gates</small></div></div><div className="scope-item"><span>03</span><div><b>Deterministic verdict engine</b><small>Abstains where scorer evidence is missing</small></div></div></Card></div>}{validationStep === 'clarify' && <section className="panel clarify-card"><div className="eyebrow">STEP 2 · CLARIFY THE IDEA</div><h2>One question before the evidence check</h2><p>Answer this so the run can compare examples against your intended users.</p><label htmlFor="clarifier">{runEvents.find(event => event.type === 'needs_answer')?.data.question as string || 'How many hours will the first version take?'}</label><textarea id="clarifier" maxLength={1000} value={clarifier} onChange={event => setClarifier(event.target.value)} placeholder="Estimated hours, or not sure"/><div className="clarify-actions"><button className="button button-quiet" onClick={() => setClarifier('Not sure yet')}>Use “not sure yet”</button><button className="button button-primary" disabled={loading || clarifier.trim().length < 1} onClick={() => void answerClarifier()}>Continue to verdict engine <span><ArrowRight size={16}/></span></button></div></section>}{validationStep === 'running' && <LivePanel events={runEvents}/>}{validationStep === 'result' && activeIdea && <><div className="result-toolbar"><button className="text-button" onClick={() => setValidationStep('input')}><ArrowLeft size={16}/> Edit idea</button><span className="prototype-note">Saved version {activeIdea.version}</span></div><Suspense fallback={<Skeleton className="skeleton-card"/>}><m.div initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={reducedMotion ? undefined : { opacity: 1, y: 0 }} transition={{ duration: .35 }}><VerdictResult idea={activeIdea} onChallenge={() => setChallengeOpen(value => !value)} onWhatIf={() => void requestWhatIf()} challengeOpen={challengeOpen} challengeDimension={challengeDimension} setChallengeDimension={setChallengeDimension} challengeClaim={challengeClaim} setChallengeClaim={setChallengeClaim} onSubmitChallenge={() => void submitChallenge()}/></m.div></Suspense>{whatIfOpen && <div className="panel whatif-panel"><div><span className="eyebrow">WHAT-IF · ENGINE RESULT</span><h3>Evidence-based scenario</h3><p>{whatIfMessage || 'Request a what-if calculation from the verdict engine.'}</p>{whatIfChange && <button className="button button-primary" disabled={applyingWhatIf} onClick={() => void applyWhatIf()}>{applyingWhatIf ? 'Revalidating…' : `Apply change and save version ${activeIdea.version + 1}`}</button>}</div><button className="button button-quiet" onClick={() => setWhatIfOpen(false)}>Close</button></div>}</>}</>}

        {page === 'History' && <><PageTitle eyebrow="PRIVATE WORKSPACE" title="Your saved ideas and versions." subtitle="History is account-scoped and loaded from the project profile service."/><div className="history-toolbar"><div className="input-action compact"><span><Search size={16}/></span><input aria-label="Search ideas" placeholder="Search your ideas" value={historyQuery} onChange={event => setHistoryQuery(event.target.value)}/></div><RadixSelect.Root value={historyFilter} onValueChange={setHistoryFilter}><RadixSelect.Trigger className="radix-select-trigger" aria-label="Filter verdict"><RadixSelect.Value/><RadixSelect.Icon><ChevronDown size={15}/></RadixSelect.Icon></RadixSelect.Trigger><RadixSelect.Portal><RadixSelect.Content className="radix-select-content" position="popper"><RadixSelect.Viewport>{["All verdicts", "GO", "PIVOT", "NO-GO", "INSUFFICIENT EVIDENCE"].map(value => <RadixSelect.Item className="radix-select-item" key={value} value={value}><RadixSelect.ItemText>{value}</RadixSelect.ItemText></RadixSelect.Item>)}</RadixSelect.Viewport></RadixSelect.Content></RadixSelect.Portal></RadixSelect.Root><span className="result-count">{filteredIdeas.length} ideas</span></div><Table><div className="table-head" role="row"><span role="columnheader">IDEA</span><span role="columnheader">VERDICT</span><span role="columnheader">SCORE</span><span role="columnheader">VERSION</span><span role="columnheader"><span className="sr-only">Open</span></span></div>{filteredIdeas.map(idea => <m.div variants={reducedMotion ? undefined : itemMotion} className="table-row" role="row" tabIndex={0} key={`${idea.id}-${idea.version}`} onClick={() => void openIdea(idea)} onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); void openIdea(idea) } }}><div className="table-idea" role="cell"><span className="idea-thumb"><Sparkles size={17}/></span><span><b>{idea.name}</b><small>{idea.category}</small></span></div><span role="cell" className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><b role="cell" className="table-score">{idea.score ?? '—'}<small>{idea.score == null ? '' : '/100'}</small></b><span role="cell" className="table-date">v{idea.version}</span><span role="cell"><button className="row-more" aria-label={`Open ${idea.name}`}><ArrowUpRight size={17}/></button></span></m.div>)}</Table>{!filteredIdeas.length && <EmptyState title={ideas.length ? "No matching ideas" : "No saved ideas yet"}>Validate an idea or save a market record from Discover.</EmptyState>}</>}

        {page === 'Compare' && <><PageTitle eyebrow="SIDE BY SIDE" title="Compare saved versions." subtitle="The profile service returns both ideas; scores remain blank where the engine abstained."/>{ideas.length >= 2 ? <><div className="compare-selectors"><label>IDEA ONE<Select label="Idea one" value={compareA} onValueChange={setCompareA} options={ideas.map(idea => ({ value: idea.id, label: idea.name }))}/></label><span className="versus">VS</span><label>IDEA TWO<Select label="Idea two" value={compareB} onValueChange={setCompareB} options={ideas.map(idea => ({ value: idea.id, label: idea.name }))}/></label></div><button className="button button-primary compare-action" onClick={() => void loadCompare()}>Compare ideas <GitCompareArrows size={16}/></button>{comparison && <Suspense fallback={<Skeleton className="skeleton-card"/>}><ComparePanel ideaA={comparison[0]} ideaB={comparison[1]}/></Suspense>}</> : <div className="empty-state">Save at least two ideas to compare them.</div>}</>}

        {page === 'Profile' && <><PageTitle eyebrow="YOUR ACCOUNT" title="Profile & preferences." subtitle="Your saved profile is used by the verdict engine to calculate student-specific feasibility."/><div className="profile-layout"><form className="panel profile-form" onSubmit={updateProfile}><div className="panel-heading"><span className="avatar large">{user.email.slice(0, 2).toUpperCase()}</span><div><h2>{user.email}</h2><p>Authenticated account · private profile</p></div></div><div className="field-row"><TagField label="Skills, comma separated" value={profile.skills} onChange={skills => setProfile(current => ({ ...current, skills }))}/><label>Hours per week<input required type="number" min="1" max="80" value={profile.hours} onChange={event => setProfile(current => ({ ...current, hours: event.target.value }))}/></label></div><div className="field-row"><label>Weeks available<input required type="number" min="1" max="52" value={profile.weeks} onChange={event => setProfile(current => ({ ...current, weeks: event.target.value }))}/></label><label>Team size<Select label="Team size" value={profile.team} onValueChange={team => setProfile(current => ({ ...current, team }))} options={["Solo", "2 people", "3 people", "4 people", "5 people"]}/></label></div><label>Compute available<Select label="Compute available" value={profile.compute} onValueChange={compute => setProfile(current => ({ ...current, compute }))} options={["Laptop", "Cloud credits", "Paid compute"]}/></label><label>Primary goal<Select label="Primary goal" value={profile.goal} onValueChange={goal => setProfile(current => ({ ...current, goal }))} options={["Startup", "Portfolio", "Course project"]}/></label><TagField label="Interests, comma separated" value={profile.interests} onChange={interests => setProfile(current => ({ ...current, interests }))}/>{profileDirty && <div className="profile-save-bar"><span>Unsaved profile changes</span><button className="button button-lime" type="submit" disabled={loading}>{loading ? 'Saving…' : 'Save profile'} <Check size={16}/></button></div>}</form><aside className="profile-aside"><div className="profile-tip"><span><Sparkles size={16}/></span><div className="eyebrow">YOUR PROFILE</div><h3>Context changes<br/>the feasibility call.</h3><p>Hours, team size, skills and project goal feed your personalized rules-based evaluation.</p></div><AppearanceSettings theme={themePreference} setTheme={setThemePreference} reduceMotion={reduceAnimations} setReduceMotion={setReduceAnimations}/><div className="privacy-card"><b>Account & privacy</b><p>Your ideas and profile are scoped to your account. Passwords are hashed by the profile service; the browser stores only an expiring access token.</p></div></aside></div></>}
        </m.div></AnimatePresence>
      </div><footer className="page-footer"><span>GO / NO-GO <i>·</i> PROJECT SNAPSHOT · 2,354 PUBLIC CARDS</span><span>THE VERDICT ENGINE ABSTAINS WHEN EVIDENCE IS MISSING <i><Sparkles size={16}/></i></span></footer>
    </main>
    {approval && <Dialog.Root open onOpenChange={open => { if (!open) setApproval(null) }}><Dialog.Portal><Dialog.Overlay className="modal-backdrop"/><Dialog.Content className="approval-modal" aria-labelledby="approval-title"><button className="modal-close" aria-label="Close approval request" onClick={() => setApproval(null)}><X size={18}/></button><span className="approval-icon"><ShieldCheck size={22}/></span><div className="eyebrow">OPTIONAL RESEARCH APPROVAL</div><Dialog.Title id="approval-title">{approval.validate ? 'Extend the validation budget?' : 'Approve deeper discovery?'}</Dialog.Title><p>{approval.reason} The decision is saved with this run.</p><div className="approval-cost"><span>{approval.validate ? 'Additional spending limit' : 'Estimated cost'}</span><b>${approval.cost.toFixed(2)}</b></div><div className="approval-actions"><button className="button button-quiet" disabled={loading} onClick={() => void decideApproval(false)}>Decline</button><button className="button button-primary" disabled={loading} onClick={() => void decideApproval(true)}>Approve <span><ArrowUpRight size={16}/></span></button></div></Dialog.Content></Dialog.Portal></Dialog.Root>}
    <Toaster position="bottom-right" theme={theme} richColors/>
  </div>
}

function CountUp({ value }: { value: number }) { const [display, setDisplay] = useState(0); const reduced = useAppReducedMotion(); useEffect(() => { if (reduced) return; let frame = 0; const start = performance.now(); const tick = (time: number) => { const progress = Math.min((time - start) / 700, 1); setDisplay(Math.round(value * progress)); if (progress < 1) frame = requestAnimationFrame(tick) }; frame = requestAnimationFrame(tick); return () => cancelAnimationFrame(frame) }, [value, reduced]); return <>{(reduced ? value : display).toLocaleString('en-US')}</> }
function Stat({ label, value, change, icon, accent = false }: { label: string; value: string; change: string; icon: React.ReactNode; accent?: boolean }) { const reduced = useAppReducedMotion(); return <m.article variants={reduced ? undefined : itemMotion} className={`stat-card ${accent ? 'stat-accent' : ''}`}><div className="stat-top"><span>{label}</span><i>{icon}</i></div><div className="stat-value">{value === '2,354' ? <CountUp value={2354}/> : value}</div><div className="stat-change">{change}</div></m.article> }
function TagField({ label, value, onChange }: { label: string; value: string; onChange: (next: string) => void }) {
  const [draft, setDraft] = useState('')
  const tags = value.split(',').map(tag => tag.trim()).filter(Boolean)
  function add() { const next = [...tags]; for (const tag of draft.split(',').map(item => item.trim()).filter(Boolean)) if (!next.some(item => item.toLowerCase() === tag.toLowerCase())) next.push(tag); if (next.length !== tags.length) onChange(next.join(', ')); setDraft('') }
  return <div className="tag-field"><label>{label}<input value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ',') { event.preventDefault(); add() } }} onBlur={add} placeholder={`Add ${label.toLowerCase().replace(', comma separated', '')} and press Enter`}/></label><div className="tag-chips" aria-label={`${label} tags`}>{tags.map(tag => <span className="tag-chip" key={tag}>{tag}<button type="button" aria-label={`Remove ${tag}`} onClick={() => onChange(tags.filter(item => item !== tag).join(', '))}><X size={14}/></button></span>)}</div></div>
}
function PageTitle({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) { return <PageHeader eyebrow={eyebrow} title={title} subtitle={subtitle}/> }
function IdeaRow({ idea, onClick }: { idea: Idea; onClick: () => void }) { const reduced = useAppReducedMotion(); return <m.button variants={reduced ? undefined : itemMotion} className="activity-row" onClick={onClick}><span className="activity-marker"><Sparkles size={18}/></span><span className="activity-info"><b>{idea.name}</b><small>{idea.category}</small></span><Badge verdict={idea.verdict}/><span className="activity-score">{idea.score ?? 'Not scored'}<small>{idea.score == null ? '' : ' / 100'}</small></span><span className="activity-date">v{idea.version}</span><span className="activity-arrow"><ArrowUpRight size={16}/></span></m.button> }
function formatDate(value: string | null) { if (!value) return 'Date unavailable'; const date = new Date(value); return Number.isNaN(date.valueOf()) ? 'Date unavailable' : new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }).format(date) }
function showCustomer(value: string) {
  const clean = value.trim()
  return Boolean(clean) && !/^unspecified$/i.test(clean) && clean.length < 80
    && !/[.!?]|\[[0-9]+\]|https?:\/\//i.test(clean)
    && !/^(?:this|that|example|instance|our|my|the|a|an|it|you|we|they|any|many|more|what|where|when|how|why)\b/i.test(clean)
    && !/,\s+(?:and|or)\b/i.test(clean)
}
function MarketCardView({ card, saved, busy, onSave, onValidate }: { card: MarketCard; saved: boolean; busy: boolean; onSave: () => void; onValidate: () => void }) { const reduced = useAppReducedMotion(); return <m.article variants={reduced ? undefined : itemMotion} whileHover={reduced ? undefined : { y: -3 }} className="discovery-card"><div className="discovery-top"><span className="idea-number">{card.source.toUpperCase()}</span><span className="source-date">{formatDate(card.published_at)}</span></div>{card.niche_tags.length > 0 && <div className="eyebrow">{card.niche_tags.join(' · ')}</div>}<h3>{card.name}</h3><p>{card.summary || card.problem}</p>{showCustomer(card.customer) && <div className="market-customer">For: {card.customer}</div>}<div className="discovery-footer"><a className="source-link" href={card.url} target="_blank" rel="noreferrer">Original source <ArrowUpRight size={14}/></a><button onClick={onValidate}>Validate idea <ArrowRight size={14}/></button><button className="save-idea" disabled={busy || saved} aria-label={saved ? 'Already saved' : `Save ${card.name}`} onClick={onSave}>{saved ? <Check size={16}/> : <Plus size={16}/>}</button></div></m.article> }
function LivePanel({ events }: { events: ApiEvent[] }) { return <div className="live-panel"><div className="live-head"><span className="live-pulse"/> LIVE RUN EVENTS <span>SERVER SENT EVENTS</span></div>{events.length ? <div className="live-events">{events.map((event, index) => <p key={`${event.id}-${index}`}><i>{event.type === 'done' ? <Check size={15}/> : <RefreshCw size={15}/>}</i> {event.type.replaceAll('_', ' ')} <small>{String(event.data.agent || event.data.tool || event.data.verdict || '')}</small></p>)}</div> : <div><Skeleton className="skeleton-card"/><p className="live-empty">Connecting to the gateway event stream…</p></div>}<div className="live-cost">Run spend <b>shown by event stream</b><span>Reconnect uses Last-Event-ID</span></div></div> }
