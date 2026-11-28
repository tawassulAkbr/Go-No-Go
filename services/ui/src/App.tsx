import { useEffect, useState, type FormEvent } from 'react'

type Page = 'Overview' | 'Discover' | 'Validate' | 'History' | 'Compare' | 'Profile' | 'Auth'
type Verdict = 'GO' | 'PIVOT' | 'NO-GO' | 'INSUFFICIENT EVIDENCE'
type Dimension = { name: string; score: number; reason: string }
type Idea = { id: string; name: string; category: string; description: string; verdict: Verdict; score: number; date: string; dimensions: Dimension[]; saved?: boolean; version: number; sourceCount: number }
type Profile = { skills: string; hours: string; weeks: string; team: string; compute: string; goal: string; interests: string }

const storageKeys = { ideas: 'gonogo-demo-ideas', profile: 'gonogo-demo-profile', user: 'gonogo-demo-user', auth: 'gonogo-demo-auth' }
const baseDimensions = [
  { name: 'Demand & pain', score: 4.2, reason: 'Signals suggest a real user problem worth validating.' },
  { name: 'Competition', score: 2.8, reason: 'Existing alternatives leave room to differentiate.' },
  { name: 'Differentiation', score: 3.9, reason: 'The proposed angle has a clear point of difference.' },
  { name: 'Feasibility', score: 4.4, reason: 'Scope appears manageable for the available time.' },
  { name: 'Risk', score: 3.8, reason: 'No major blocker is represented in this demo.' },
  { name: 'Learning value', score: 4.7, reason: 'Good opportunity to build and demonstrate useful skills.' },
]
const starterIdeas: Idea[] = [
  { id: 'studynest', name: 'StudyNest', category: 'EdTech · Study tools', description: 'A study planner that turns course deadlines into a realistic weekly plan.', verdict: 'GO', score: 78, date: 'Today, 10:42 AM', dimensions: baseDimensions, version: 1, sourceCount: 4 },
  { id: 'localloop', name: 'LocalLoop', category: 'Marketplace · Sustainability', description: 'A local directory that helps people find refill and repair shops.', verdict: 'PIVOT', score: 61, date: 'Yesterday', dimensions: baseDimensions.map((d, i) => ({ ...d, score: [3.3, 3.8, 3.2, 3.3, 3.1, 3.5][i] })), version: 1, sourceCount: 2 },
  { id: 'fittrack', name: 'FitTrack AI', category: 'Health · Personalization', description: 'A personal fitness coach that adapts workouts to wearable data.', verdict: 'NO-GO', score: 43, date: 'Nov 24, 2026', dimensions: baseDimensions.map((d, i) => ({ ...d, score: [2.7, 2.2, 2.5, 2.1, 2.4, 3.7][i] })), version: 1, sourceCount: 3 },
]
const discoveryIdeas = [
  { name: 'Campus skill swap', category: 'EdTech · Student life', description: 'A trusted marketplace for students to teach each other practical skills.', verdict: 'GO' as const, score: 82 },
  { name: 'Refill route planner', category: 'Climate · Local commerce', description: 'Help neighborhood shops build a loyal refill community with smarter routes.', verdict: 'GO' as const, score: 76 },
  { name: 'Quiet hours, together', category: 'Wellness · Productivity', description: 'A gentle accountability space for focused work sessions with friends.', verdict: 'PIVOT' as const, score: 64 },
  { name: 'ClubKit', category: 'Student life · Organization', description: 'Simple tools for student clubs to manage members, events, and budgets.', verdict: 'GO' as const, score: 73 },
  { name: 'Repair Circle', category: 'Climate · Local commerce', description: 'Connect people with nearby repair experts before they replace an item.', verdict: 'PIVOT' as const, score: 59 },
  { name: 'Portfolio Sprint', category: 'EdTech · Career', description: 'A guided project sprint that helps students turn skills into portfolio work.', verdict: 'GO' as const, score: 79 },
]
const sourceExamples = [
  { label: 'GitHub project search', url: 'https://github.com/search?q=student+study+planner&type=repositories' },
  { label: 'Reddit community search', url: 'https://www.reddit.com/search/?q=student%20study%20planner' },
  { label: 'Product Hunt discovery', url: 'https://www.producthunt.com/search?q=study%20planner' },
]
const defaultProfile: Profile = { skills: 'React, Python, UI design', hours: '12', weeks: '8', team: 'Solo', compute: 'Laptop / cloud credits', goal: 'Portfolio', interests: 'Education, productivity, climate' }
const navItems: { name: Page; icon: string }[] = [
  { name: 'Overview', icon: '◫' }, { name: 'Discover', icon: '✳' }, { name: 'Validate', icon: '⌕' },
  { name: 'History', icon: '◷' }, { name: 'Compare', icon: '⇄' },
]

function readStored<T>(key: string, fallback: T): T {
  try { const raw = window.localStorage.getItem(key); return raw ? JSON.parse(raw) as T : fallback } catch { return fallback }
}

function verdictFor(score: number, sources: number): Verdict {
  if (sources < 3) return 'INSUFFICIENT EVIDENCE'
  if (score >= 70) return 'GO'
  if (score >= 50) return 'PIVOT'
  return 'NO-GO'
}

function makeIdea(name: string, description: string, answer: string, profile: Profile): Idea {
  const adjustment = answer === 'Campus communities' ? 0.4 : answer === 'Not sure yet' ? -0.5 : 0
  const hours = Number(profile.hours) || 8
  const feasibility = Math.max(1, Math.min(5, 2.8 + hours / 10 + (profile.team !== 'Solo' ? 0.4 : 0)))
  const dims = baseDimensions.map((d, i) => ({ ...d, score: i === 3 ? Number(feasibility.toFixed(1)) : i === 0 ? Number(Math.max(1, Math.min(5, d.score + adjustment)).toFixed(1)) : d.score }))
  const sources = answer ? 4 : 2
  const score = Math.round(dims.reduce((sum, d) => sum + d.score, 0) / dims.length * 20)
  return { id: `idea-${Date.now()}`, name: name.slice(0, 48), category: 'New validation · Your idea', description, verdict: verdictFor(score, sources), score, date: 'Just now', dimensions: dims, version: 1, sourceCount: sources }
}

export default function App() {
  const [page, setPage] = useState<Page>('Overview')
  const [ideas, setIdeas] = useState<Idea[]>(() => readStored(storageKeys.ideas, starterIdeas))
  const [profile, setProfile] = useState<Profile>(() => readStored(storageKeys.profile, defaultProfile))
  const [user, setUser] = useState(() => readStored(storageKeys.user, { name: 'Alex Khan', email: 'alex@university.edu' }))
  const [signedIn, setSignedIn] = useState(() => readStored(storageKeys.auth, true))
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')
  const [authName, setAuthName] = useState('')
  const [authEmail, setAuthEmail] = useState('alex@university.edu')
  const [authPassword, setAuthPassword] = useState('studentpass')
  const [authError, setAuthError] = useState('')
  const [ideaText, setIdeaText] = useState('')
  const [audience, setAudience] = useState('')
  const [niche, setNiche] = useState('')
  const [discoveryRunning, setDiscoveryRunning] = useState(false)
  const [validationStep, setValidationStep] = useState<'input' | 'running' | 'clarify' | 'result'>('input')
  const [clarifier, setClarifier] = useState('')
  const [activeIdeaId, setActiveIdeaId] = useState('studynest')
  const [compareA, setCompareA] = useState('studynest')
  const [compareB, setCompareB] = useState('localloop')
  const [historyQuery, setHistoryQuery] = useState('')
  const [historyFilter, setHistoryFilter] = useState('All verdicts')
  const [approval, setApproval] = useState(false)
  const [whatIf, setWhatIf] = useState(false)
  const [challengeOpen, setChallengeOpen] = useState(false)
  const [challenge, setChallenge] = useState('')
  const [toast, setToast] = useState('')

  const activeIdea = ideas.find(idea => idea.id === activeIdeaId) ?? ideas[0]
  const filteredDiscoveries = discoveryIdeas.filter(idea => `${idea.name} ${idea.category} ${idea.description}`.toLowerCase().includes(niche.trim().toLowerCase()))
  const filteredHistory = ideas.filter(idea => idea.name.toLowerCase().includes(historyQuery.toLowerCase()) && (historyFilter === 'All verdicts' || idea.verdict === historyFilter))

  useEffect(() => { window.localStorage.setItem(storageKeys.ideas, JSON.stringify(ideas)) }, [ideas])
  useEffect(() => { window.localStorage.setItem(storageKeys.profile, JSON.stringify(profile)) }, [profile])
  useEffect(() => { window.localStorage.setItem(storageKeys.user, JSON.stringify(user)) }, [user])
  useEffect(() => { window.localStorage.setItem(storageKeys.auth, JSON.stringify(signedIn)) }, [signedIn])

  function notify(message: string) { setToast(message); window.setTimeout(() => setToast(''), 2600) }
  function go(next: Page) { setPage(next); if (next !== 'Validate') setValidationStep('input') }
  function startDiscovery() {
    setDiscoveryRunning(true)
    window.setTimeout(() => { setDiscoveryRunning(false); setApproval(true) }, 1200)
  }
  function beginValidation(event: FormEvent) {
    event.preventDefault()
    if (ideaText.trim().length < 10) { notify('Please describe your idea in a little more detail.'); return }
    setValidationStep('running')
    window.setTimeout(() => setValidationStep('clarify'), 900)
  }
  function finishValidation(answer = clarifier) {
    const name = ideaText.trim().split(/[.!?\n]/)[0].slice(0, 48)
    const description = audience.trim() ? `${ideaText.trim()}\nFor: ${audience.trim()}` : ideaText.trim()
    const idea = makeIdea(name, description, answer, profile)
    setIdeas(current => [idea, ...current.filter(item => item.name.toLowerCase() !== name.toLowerCase())])
    setActiveIdeaId(idea.id)
    setValidationStep('result')
    notify('Sample analysis complete. No live research was run.')
  }
  function openIdea(idea: Idea) {
    setIdeaText(idea.description || idea.name)
    setActiveIdeaId(idea.id)
    setValidationStep('result')
    setPage('Validate')
  }
  function toggleSaved(id: string) {
    setIdeas(current => current.map(idea => idea.id === id ? { ...idea, saved: !idea.saved } : idea))
    notify(ideas.find(idea => idea.id === id)?.saved ? 'Removed from saved ideas.' : 'Saved to your workspace.')
  }
  function applyWhatIf() {
    if (!activeIdea) return
    const newScore = Math.min(92, activeIdea.score + 8)
    const changed = { ...activeIdea, score: newScore, verdict: verdictFor(newScore, activeIdea.sourceCount), version: activeIdea.version + 1, date: 'Just now' }
    setIdeas(current => [changed, ...current.filter(item => item.id !== changed.id)])
    setWhatIf(false)
    notify(`Version ${changed.version} created. Sample score: ${changed.score}/100.`)
  }
  function authenticate(event: FormEvent) {
    event.preventDefault()
    setAuthError('')
    if (!authEmail.includes('@') || authPassword.length < 6) { setAuthError('Enter a valid email and a password of at least 6 characters.'); return }
    const nextUser = { name: authName.trim() || authEmail.split('@')[0], email: authEmail }
    setUser(nextUser); setSignedIn(true); setPage('Overview')
    notify(authMode === 'signup' ? 'Demo account created on this device.' : 'Signed in to this browser demo.')
  }
  function saveProfile(event: FormEvent) { event.preventDefault(); notify('Profile saved on this device. Recommendations use these demo values.') }

  if (!signedIn || page === 'Auth') return <div className="auth-wrap"><form className="panel auth-card" onSubmit={authenticate}>
    <a className="brand auth-brand" href="#home" onClick={event => event.preventDefault()}><span className="brand-mark">g<span>·</span></span><span className="brand-name">go / no-go<small>IDEA INTELLIGENCE</small></span></a>
    <div className="eyebrow">{authMode === 'login' ? 'WELCOME BACK' : 'CREATE YOUR WORKSPACE'}</div><h1>{authMode === 'login' ? <>Your next idea<br/>starts here.</> : <>Make room for<br/>your next idea.</>}</h1>
    {authMode === 'signup' && <label>Your name<input required value={authName} onChange={event => setAuthName(event.target.value)} placeholder="Alex Khan"/></label>}
    <label>Email address<input required type="email" value={authEmail} onChange={event => setAuthEmail(event.target.value)}/></label>
    <label>Password<input required minLength={6} type="password" value={authPassword} onChange={event => setAuthPassword(event.target.value)}/></label>
    {authError && <p className="auth-error" role="alert">{authError}</p>}
    <button className="button button-primary" type="submit">{authMode === 'login' ? 'Sign in' : 'Create account'} <span>↗</span></button>
    <div className="auth-foot">{authMode === 'login' ? 'New to Go / No-Go?' : 'Already have an account?'} <button type="button" onClick={() => { setAuthMode(authMode === 'login' ? 'signup' : 'login'); setAuthError('') }}>{authMode === 'login' ? 'Create an account' : 'Sign in'}</button></div>
    <small className="auth-demo">Local demo only · credentials are not sent to a server</small>
  </form></div>

  return <div className="app-shell">
    <aside className="sidebar">
      <button className="brand brand-button" onClick={() => go('Overview')}><span className="brand-mark">g<span>·</span></span><span className="brand-name">go / no-go<small>IDEA INTELLIGENCE</small></span></button>
      <div className="workspace-label">WORKSPACE <span>⌄</span></div>
      <nav>{navItems.map(item => <button key={item.name} className={`nav-item ${page === item.name ? 'active' : ''}`} onClick={() => go(item.name)}><span className="nav-icon">{item.icon}</span>{item.name}{item.name === 'History' && <span className="nav-count">{ideas.length}</span>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="usage-card"><div className="usage-heading">Demo research credits <span>ⓘ</span></div><div className="usage-meter"><i/></div><p><b>28</b> of 100 used</p><button onClick={() => notify('Credits are illustrative in this local prototype.')}>How credits work <span>→</span></button></div>
        <button className={`nav-item ${page === 'Profile' ? 'active' : ''}`} onClick={() => go('Profile')}><span className="nav-icon">⚙</span>Profile & settings</button>
        <button className="user-profile" onClick={() => go('Profile')}><span className="avatar">{user.name.slice(0, 2).toUpperCase()}</span><span><b>{user.name}</b><small>{user.email}</small></span><span className="user-more">···</span></button>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <b>{page}</b></div><div className="top-actions"><span className="status-chip"><i/> Demo mode · sample analysis</span><button className="icon-button" aria-label="Notifications" onClick={() => notify('You are all caught up.')}>♧</button><span className="top-avatar">{user.name.slice(0, 2).toUpperCase()}</span></div></header>
      <div className="page-content">
        {page === 'Overview' && <>
          <div className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-dot"/> YOUR PROJECT RADAR</div><h1>Good morning, {user.name.split(' ')[0]} <span className="wave">✳</span></h1><p className="page-subtitle">Let's find your next great idea.</p></div><button className="button button-primary" onClick={() => go('Discover')}><span>＋</span> Find an idea <span className="button-arrow">↗</span></button></div>
          <section className="hero-card"><div className="hero-copy"><div className="hero-tag"><span/> YOUR NEXT MOVE</div><h2>Big ideas start<br/>with the <em>right signal.</em></h2><p>Explore what's emerging, or pressure-test an idea<br className="desktop-only"/> that's already on your mind.</p><div className="hero-actions"><button className="button button-lime" onClick={() => go('Discover')}>Explore ideas <span>↗</span></button><button className="hero-link" onClick={() => go('Validate')}>I have an idea <span>→</span></button></div></div><div className="hero-art" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit orbit-three"/><span className="orb-dot dot-a"/><span className="orb-dot dot-b"/><span className="orb-dot dot-c"/><span className="orb-core">✳</span><span className="art-label label-one">IDEA SIGNAL <b>↑</b></span><span className="art-label label-two">SAMPLE DATA</span></div><div className="hero-index">DEMO <span>/ UI</span></div></section>
          <section className="stats-grid"><Stat label="Ideas in your history" value={String(ideas.length).padStart(2, '0')} change="Saved on this device" icon="✳"/><Stat label="Validations run" value={String(ideas.filter(idea => idea.id.startsWith('idea-')).length).padStart(2, '0')} change="Sample analysis only" icon="⌕"/><Stat label="Saved for later" value={String(ideas.filter(idea => idea.saved).length).padStart(2, '0')} change="Your shortlist" icon="☆" accent/></section>
          <section className="section-block"><div className="section-heading"><div><div className="eyebrow">YOUR WORKSPACE</div><h2>Recent activity</h2></div><button className="text-button" onClick={() => go('History')}>View all activity <span>→</span></button></div><div className="activity-list">{ideas.slice(0, 4).map(idea => <IdeaRow key={idea.id} idea={idea} onClick={() => openIdea(idea)}/>)}</div></section>
          <div className="bottom-note"><span>✳</span> Ideas and verdicts here are saved in this browser only. <button onClick={() => go('Profile')}>Edit profile →</button></div>
        </>}

        {page === 'Discover' && <>
          <PageTitle eyebrow="DISCOVER MODE" title="Find your next idea." subtitle="Explore sample opportunities and filter by a topic that interests you."/>
          <div className="discover-form"><label htmlFor="niche">What are you curious about?</label><div className="input-action"><span>⌕</span><input id="niche" placeholder="Try EdTech, climate, student life, or AI tools" value={niche} onChange={event => setNiche(event.target.value)}/><button className="button button-primary" onClick={startDiscovery} disabled={discoveryRunning}>{discoveryRunning ? 'Searching…' : <>Explore <span>↗</span></>}</button></div><div className="suggestions"><span>Try:</span>{['EdTech', 'Climate', 'Student life', 'AI tools'].map(topic => <button key={topic} onClick={() => setNiche(topic)}>{topic}</button>)}<button onClick={() => setNiche('')}>Clear filter</button></div></div>
          {discoveryRunning && <LivePanel/>}
          <div className="section-heading result-heading"><div><div className="eyebrow">SAMPLE OPPORTUNITIES</div><h2>Ideas worth a closer look</h2></div><span className="result-count">{filteredDiscoveries.length} ideas</span></div>
          {filteredDiscoveries.length ? <div className="idea-cards">{filteredDiscoveries.map((idea, index) => <article className="discovery-card" key={idea.name}><div className="discovery-top"><span className="idea-number">0{index + 1}</span><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span></div><div className="eyebrow">{idea.category}</div><h3>{idea.name}</h3><p>{idea.description}</p><div className="discovery-footer"><span>Demo fit <b>{idea.score}</b></span><button onClick={() => { setIdeaText(idea.description); setAudience(''); setClarifier(''); setValidationStep('input'); setPage('Validate') }}>Validate idea <span>→</span></button><button className="save-idea" aria-label={`Save ${idea.name}`} onClick={() => saveDiscovery(idea.name, idea.category, idea.description, idea.verdict, idea.score, ideas, setIdeas, notify)}>{ideas.some(saved => saved.id === slug(idea.name) && saved.saved) ? '★' : '☆'}</button></div></article>)}</div> : <div className="empty-state"><b>No sample ideas match “{niche}”.</b><p>Try a broader topic or clear the filter.</p><button className="button button-quiet" onClick={() => setNiche('')}>Clear search</button></div>}
          <p className="prototype-note">Sample opportunities for the UI demo. No live market search was performed.</p>
        </>}

        {page === 'Validate' && <>
          <PageTitle eyebrow="VALIDATE MODE" title="Put your idea to the test." subtitle="Walk through a sample evaluation. The real research services are not connected yet."/>
          {validationStep !== 'result' && <div className="validate-layout"><form className="panel validate-form" onSubmit={beginValidation}><div className="panel-heading"><span className="panel-icon">⌕</span><div><h2>Tell us what you're thinking</h2><p>Share what you're building and who it helps.</p></div></div><label htmlFor="idea">Your idea <span>REQUIRED</span></label><textarea id="idea" minLength={10} placeholder="What are you building? Who is it for, and what problem does it solve?" value={ideaText} onChange={event => setIdeaText(event.target.value)}/><div className="field-row"><label>Who is it for?<input value={audience} onChange={event => setAudience(event.target.value)} placeholder="e.g. university students"/></label><label>Project goal<select value={profile.goal} onChange={event => setProfile(current => ({ ...current, goal: event.target.value }))}><option>Portfolio</option><option>Startup</option><option>Course project</option></select></label></div><button className="button button-primary run-button" disabled={validationStep === 'running'} type="submit">{validationStep === 'running' ? <><span className="spinner light"/> Reading your idea…</> : <>Start sample validation <span>↗</span></>}</button><p className="privacy-note">✳ Demo mode: no idea is sent to an AI or external service.</p></form><section className="panel scope-panel"><div className="eyebrow">VALIDATION FLOW</div><h3>Evidence first.<br/>Then a verdict.</h3><div className="scope-item"><span>01</span><div><b>Describe the idea</b><small>Problem, audience, and approach</small></div></div><div className="scope-item"><span>02</span><div><b>Answer a clarifier</b><small>Add context that can change the result</small></div></div><div className="scope-item"><span>03</span><div><b>Review the sample card</b><small>Gates, scores, evidence and stability</small></div></div></section></div>}
          {validationStep === 'clarify' && <section className="panel clarify-card"><div className="eyebrow">STEP 2 · ONE QUICK CLARIFIER</div><h2>How will your target users first discover this?</h2><p>In a real run, this question would be selected because the answer could affect demand and feasibility.</p><label htmlFor="clarifier">Choose the closest answer</label><select id="clarifier" value={clarifier} onChange={event => setClarifier(event.target.value)}><option value="">Select an answer</option><option>Campus communities</option><option>Social media</option><option>Search and app stores</option><option>Not sure yet</option></select><div className="clarify-actions"><button className="button button-quiet" onClick={() => { setClarifier('Not sure yet'); finishValidation('Not sure yet') }}>Skip for now</button><button className="button button-primary" disabled={!clarifier} onClick={() => finishValidation(clarifier)}>Continue to sample result <span>→</span></button></div></section>}
          {validationStep === 'running' && <LivePanel/>}
          {validationStep === 'result' && activeIdea && <><div className="result-toolbar"><button className="text-button" onClick={() => setValidationStep('input')}>← Edit idea</button><span className="prototype-note">Sample result · version {activeIdea.version}</span></div><VerdictResult idea={activeIdea} onSave={() => toggleSaved(activeIdea.id)} onChallenge={() => setChallengeOpen(value => !value)} onWhatIf={() => setWhatIf(value => !value)} challengeOpen={challengeOpen} challenge={challenge} setChallenge={setChallenge} onSubmitChallenge={() => { setChallengeOpen(false); notify('Challenge recorded in this demo.') }}/>{whatIf && <div className="panel whatif-panel"><div><span className="eyebrow">WHAT-IF · CREATE VERSION {activeIdea.version + 1}</span><h3>Explore an improvement</h3><p>Apply an illustrative +8 point change to see a new version in your history.</p></div><label>Potential improvement<select defaultValue="Narrow the first release"><option>Narrow the first release</option><option>Interview target users</option><option>Strengthen evidence coverage</option></select></label><button className="button button-primary" onClick={applyWhatIf}>Apply sample change <span>↗</span></button></div>}</>}
        </>}

        {page === 'History' && <><PageTitle eyebrow="YOUR WORKSPACE" title="Ideas with a history." subtitle="Your saved runs live in this browser. Open one to review or create another version."/><div className="history-toolbar"><div className="input-action compact"><span>⌕</span><input aria-label="Search ideas" placeholder="Search your ideas" value={historyQuery} onChange={event => setHistoryQuery(event.target.value)}/></div><select aria-label="Filter verdict" value={historyFilter} onChange={event => setHistoryFilter(event.target.value)}><option>All verdicts</option><option>GO</option><option>PIVOT</option><option>NO-GO</option><option>INSUFFICIENT EVIDENCE</option></select><span className="result-count">{filteredHistory.length} ideas</span></div><div className="panel history-table"><div className="table-head"><span>IDEA</span><span>VERDICT</span><span>FIT SCORE</span><span>LAST RUN</span><span/></div>{filteredHistory.map(idea => <div className="table-row" key={idea.id} onClick={() => openIdea(idea)}><div className="table-idea"><span className="idea-thumb">{idea.name.slice(0, 1)}</span><span><b>{idea.name}</b><small>{idea.category} · v{idea.version}</small></span></div><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><b className="table-score">{idea.score}<small>/100</small></b><span className="table-date">{idea.date}</span><button className="row-more" aria-label={`Open ${idea.name}`}>↗</button></div>)}</div>{!filteredHistory.length && <div className="empty-state">No ideas match these filters.</div>}<button className="button button-quiet" onClick={() => go('Discover')}>＋ Explore another idea</button></>}

        {page === 'Compare' && <><PageTitle eyebrow="SIDE BY SIDE" title="Make the trade-offs clear." subtitle="Choose two saved ideas to compare their six sample dimensions."/>{ideas.length >= 2 ? <><div className="compare-selectors"><label>IDEA ONE<select value={compareA} onChange={event => setCompareA(event.target.value)}>{ideas.map(idea => <option key={idea.id} value={idea.id}>{idea.name}</option>)}</select></label><span className="versus">VS</span><label>IDEA TWO<select value={compareB} onChange={event => setCompareB(event.target.value)}>{ideas.map(idea => <option key={idea.id} value={idea.id}>{idea.name}</option>)}</select></label></div><ComparePanel ideaA={ideas.find(idea => idea.id === compareA) ?? ideas[0]} ideaB={ideas.find(idea => idea.id === compareB) ?? ideas[1]}/></> : <div className="empty-state">Save at least two ideas in History to compare them.</div>}</>}

        {page === 'Profile' && <><PageTitle eyebrow="YOUR PROFILE" title="Make it personal." subtitle="Profile values are stored in this browser and shape the sample feasibility score."/><div className="profile-layout"><form className="panel profile-form" onSubmit={saveProfile}><div className="panel-heading"><span className="avatar large">{user.name.slice(0, 2).toUpperCase()}</span><div><h2>{user.name}</h2><p>{user.email}</p></div><button type="submit" className="text-button">Save changes</button></div><div className="field-row"><label>Skills<input value={profile.skills} onChange={event => setProfile(current => ({ ...current, skills: event.target.value }))}/></label><label>Hours per week<input type="number" min="1" max="80" value={profile.hours} onChange={event => setProfile(current => ({ ...current, hours: event.target.value }))}/></label></div><div className="field-row"><label>Weeks available<input type="number" min="1" max="52" value={profile.weeks} onChange={event => setProfile(current => ({ ...current, weeks: event.target.value }))}/></label><label>Team size<select value={profile.team} onChange={event => setProfile(current => ({ ...current, team: event.target.value }))}><option>Solo</option><option>2 people</option><option>3–5 people</option></select></label></div><label>Compute available<select value={profile.compute} onChange={event => setProfile(current => ({ ...current, compute: event.target.value }))}><option>Laptop / cloud credits</option><option>Cloud credits</option><option>Basic laptop</option></select></label><label>Primary goal<select value={profile.goal} onChange={event => setProfile(current => ({ ...current, goal: event.target.value }))}><option>Startup</option><option>Portfolio</option><option>Course project</option></select></label><label>Interests<input value={profile.interests} onChange={event => setProfile(current => ({ ...current, interests: event.target.value }))}/></label><button className="button button-primary" type="submit">Save profile <span>↗</span></button><button className="signout-button" type="button" onClick={() => { setSignedIn(false); setAuthMode('login'); setPage('Auth'); notify('Signed out of this browser demo.') }}>Sign out</button></form><aside className="profile-aside"><div className="profile-tip"><span>✳</span><div className="eyebrow">WHY THIS MATTERS</div><h3>Better context.<br/>Better calls.</h3><p>Your time, skills and goals shape feasibility. These demo values stay on your device.</p></div><div className="privacy-card"><b>Account & privacy</b><p>This prototype stores your demo profile and idea history in local browser storage. It does not create a server account.</p><button onClick={() => { window.localStorage.removeItem(storageKeys.ideas); setIdeas(starterIdeas); notify('Demo history reset.') }}>Reset demo history</button></div></aside></div></>}
      </div>
      <footer className="page-footer"><span>GO / NO-GO <i>·</i> IDEA INTELLIGENCE FOR WHAT'S NEXT</span><span>LOCAL UI DEMO · NOT A LIVE VERDICT <i>✳</i></span></footer>
    </main>
    {approval && <div className="modal-backdrop" role="presentation"><section className="approval-modal" role="dialog" aria-modal="true" aria-labelledby="approval-title"><button className="modal-close" aria-label="Close approval request" onClick={() => setApproval(false)}>×</button><span className="approval-icon">↗</span><div className="eyebrow">OPTIONAL DEEP SEARCH</div><h2 id="approval-title">This step needs approval.</h2><p>A future connected version can search additional sources. The current demo only shows the approval flow; it will not start external research.</p><div className="approval-cost"><span>Estimated extra research cost</span><b>$0.18 · sample</b></div><div className="approval-actions"><button className="button button-quiet" onClick={() => { setApproval(false); notify('Showing the sample opportunities.') }}>Not now</button><button className="button button-primary" onClick={() => { setApproval(false); notify('Approval recorded. Live search is not connected.') }}>Approve demo step <span>↗</span></button></div></section></div>}
    {toast && <div className="toast" role="status">✳ &nbsp;{toast}</div>}
  </div>
}

function saveDiscovery(name: string, category: string, description: string, verdict: Verdict, score: number, ideas: Idea[], setIdeas: (update: (current: Idea[]) => Idea[]) => void, notify: (message: string) => void) {
  const id = slug(name)
  const existing = ideas.find(idea => idea.id === id)
  if (existing) { setIdeas(current => current.map(idea => idea.id === id ? { ...idea, saved: !idea.saved } : idea)); notify(existing.saved ? 'Removed from saved ideas.' : 'Saved to your workspace.'); return }
  const dimensions = baseDimensions.map(d => ({ ...d }))
  setIdeas(current => [{ id, name, category, description, verdict, score, date: 'Saved just now', dimensions, version: 1, sourceCount: 2, saved: true }, ...current])
  notify('Idea saved. Validate it to add your own sample run.')
}

function slug(value: string) { return value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '') }
function verdictClass(verdict: Verdict) { return verdict === 'GO' ? 'go' : verdict === 'PIVOT' ? 'pivot' : verdict === 'NO-GO' ? 'nogo' : 'evidence' }
function Stat({ label, value, change, icon, accent = false }: { label: string; value: string; change: string; icon: string; accent?: boolean }) { return <article className={`stat-card ${accent ? 'stat-accent' : ''}`}><div className="stat-top"><span>{label}</span><i>{icon}</i></div><div className="stat-value">{value}</div><div className="stat-change">{change}</div></article> }
function PageTitle({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) { return <div className="page-title"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="page-subtitle">{subtitle}</p></div> }
function IdeaRow({ idea, onClick }: { idea: Idea; onClick: () => void }) { return <button className="activity-row" onClick={onClick}><span className="activity-marker">✳</span><span className="activity-info"><b>{idea.name}</b><small>{idea.category}</small></span><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><span className="activity-score">{idea.score}<small> / 100</small></span><span className="activity-date">{idea.date}</span><span className="activity-arrow">↗</span></button> }
function LivePanel() { return <div className="live-panel"><div className="live-head"><span className="live-pulse"/> SAMPLE RUN <span>DEMO · NO NETWORK REQUEST</span></div><div className="live-events"><p><i>✓</i> Reading your profile <small>complete</small></p><p><i>✓</i> Preparing sample signals <small>complete</small></p><p className="live-current"><i>↻</i> Building the next step <small>working</small></p></div><div className="live-cost">Estimated spend <b>$0.00</b><span>Live agents are not connected</span></div></div> }

function VerdictResult({ idea, onSave, onChallenge, onWhatIf, challengeOpen, challenge, setChallenge, onSubmitChallenge }: { idea: Idea; onSave: () => void; onChallenge: () => void; onWhatIf: () => void; challengeOpen: boolean; challenge: string; setChallenge: (value: string) => void; onSubmitChallenge: () => void }) {
  return <section className="panel verdict-result"><div className="demo-disclaimer">SAMPLE ANALYSIS · No live agents, market search, or external evidence were used for this result.</div><div className="verdict-top"><div><div className="eyebrow">{idea.verdict === 'INSUFFICIENT EVIDENCE' ? 'EVIDENCE CHECK · SAMPLE' : 'SAMPLE VERDICT · VALIDATION COMPLETE'}</div><h2>{idea.name}</h2><p className="verdict-description">{idea.description}</p></div><div className="verdict-go"><span className={`verdict-pill ${verdictClass(idea.verdict)}`}>{idea.verdict}</span><strong>{idea.score}<small>/100</small></strong></div></div>
    <div className="verdict-summary"><div><span>STABILITY</span><b><i/> {idea.score > 74 ? 'STABLE' : 'BORDERLINE'}</b></div><p>{idea.verdict === 'INSUFFICIENT EVIDENCE' ? `Only ${idea.sourceCount} sample sources are available. Gather more evidence before interpreting a verdict.` : `This sample score is illustrative. In the real product, evidence-backed agent scores feed a deterministic verdict engine.`}</p><button onClick={onSave}>{idea.saved ? '★ Saved' : '☆ Save idea'}</button></div>
    <div className="verdict-gates">{[['Evidence coverage', idea.sourceCount >= 3 ? 'PASS' : 'NEEDS MORE', `${idea.sourceCount} example sources · 3 required`],['Feasibility', Number(idea.dimensions[3]?.score) >= 3 ? 'PASS' : 'REVIEW', `Profile: ${idea.dimensions[3]?.score.toFixed(1)} / 5`],['Risk check','REVIEW','No live risk checks were run'],['Duplicate check','REVIEW','No live duplicate search was run']].map(row => <div className="gate-row" key={row[0]}><span className="gate-check">{row[1] === 'PASS' ? '✓' : '!'}</span><b>{row[0]}</b><strong className={row[1] === 'PASS' ? '' : 'gate-review'}>{row[1]}</strong><small>{row[2]}</small></div>)}</div>
    <div className="score-section"><div className="score-section-title"><div><div className="eyebrow">THE SIGNALS</div><h3>Six dimensions, with the reasons</h3></div><span>DEMO WEIGHTS · {idea.version > 1 ? `VERSION ${idea.version}` : 'PORTFOLIO'}</span></div>{idea.dimensions.map(dimension => <div className="score-row" key={dimension.name}><span>{dimension.name}</span><div className="score-track"><i style={{ width: `${dimension.score * 20}%` }}/></div><b>{dimension.score.toFixed(1)}</b><small>{dimension.reason}</small></div>)}</div>
    <div className="evidence-section"><div><div className="eyebrow">EXAMPLE SOURCES</div><p>These are search links for interface demonstration, not sources consulted for this result.</p></div><div className="evidence-links">{sourceExamples.map(source => <a href={source.url} key={source.label} target="_blank" rel="noreferrer">{source.label} ↗</a>)}</div></div>
    <div className="verdict-bottom"><div><span>WHAT COULD CHANGE THE CALL</span><p>More direct user evidence could change demand, competition, and confidence.</p></div><div><button className="button button-quiet" onClick={onChallenge}>Challenge a claim</button><button className="button button-primary" onClick={onWhatIf}>What-if version <span>↗</span></button></div></div>
    {challengeOpen && <div className="challenge-panel"><div><div className="eyebrow">CHALLENGE A CLAIM</div><p>Which part of this sample assessment would you like reviewed?</p></div><select value={challenge} onChange={event => setChallenge(event.target.value)}><option value="">Choose a claim</option>{idea.dimensions.map(dimension => <option key={dimension.name}>{dimension.name}</option>)}</select><button className="button button-quiet" disabled={!challenge} onClick={onSubmitChallenge}>Submit challenge</button></div>}
  </section>
}

function ComparePanel({ ideaA, ideaB }: { ideaA: Idea; ideaB: Idea }) { return <section className="panel compare-panel"><div className="compare-head"><div/><div><span className="eyebrow">IDEA ONE</span><h3>{ideaA.name}</h3><span className={`verdict-pill ${verdictClass(ideaA.verdict)}`}>{ideaA.verdict} · {ideaA.score}</span></div><div><span className="eyebrow">IDEA TWO</span><h3>{ideaB.name}</h3><span className={`verdict-pill ${verdictClass(ideaB.verdict)}`}>{ideaB.verdict} · {ideaB.score}</span></div></div>{ideaA.dimensions.map((dimension, index) => { const other = ideaB.dimensions[index]; return <div className="compare-row" key={dimension.name}><span>{dimension.name}</span><div className="compare-score"><div className="score-track"><i style={{ width: `${dimension.score * 20}%` }}/></div><b>{dimension.score.toFixed(1)}</b></div><div className="compare-score"><div className="score-track muted"><i style={{ width: `${other.score * 20}%` }}/></div><b>{other.score.toFixed(1)}</b></div></div> })}<div className="compare-insight"><span>✳</span><p>Sample comparison only. The strongest score in each row is shown for review; no recommendation was generated.</p></div></section> }
