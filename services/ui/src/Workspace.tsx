import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  BrainCircuit,
  ChartNoAxesCombined,
  Check,
  CircleCheckBig,
  Compass,
  Database,
  FileStack,
  GitCompareArrows,
  Globe,
  Layers,
  Lightbulb,
  ListChecks,
  MessagesSquare,
  Network,
  NotebookPen,
  Pencil,
  Plus,
  Radar,
  Search,
  Send,
  ShieldCheck,
  Target,
  X,
} from 'lucide-react'
import CacheStatus from './CacheStatus'
import type { Idea } from './App'

export function Mark() {
  return (
    <svg className="mark" viewBox="0 0 40 40" fill="currentColor" aria-hidden="true">
      <path d="M2 22 15 9h10L11 23l6 6-5 5Z" />
      <path d="M15 21 30 6l7 7-15 15Z" />
      <path d="M23 33 38 18v10l-5 5Z" />
    </svg>
  )
}

const tiles = [
  Network,
  Globe,
  ListChecks,
  Database,
  Radar,
  BrainCircuit,
  Compass,
  Target,
  Layers,
  Lightbulb,
  ShieldCheck,
  ChartNoAxesCombined,
  MessagesSquare,
  FileStack,
  CircleCheckBig,
  BookOpen,
]
export function SignalArt() {
  return (
    <div className="signal-art" aria-hidden="true">
      <div className="medals">
        {tiles.map((Icon, i) => (
          <i key={i}>
            <Icon strokeWidth={1.8} />
          </i>
        ))}
      </div>
    </div>
  )
}

export function WorkspaceSearch({ search }: { search: (text: string) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [text, setText] = useState('')
  useEffect(() => {
    function focus(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        input.current?.focus()
      }
    }
    window.addEventListener('keydown', focus)
    return () => window.removeEventListener('keydown', focus)
  }, [])
  return (
    <form
      role="search"
      className="workspace-search"
      onSubmit={(e) => {
        e.preventDefault()
        search(text.trim())
        setText('')
        input.current?.blur()
      }}
    >
      <Search size={17} />
      <input
        ref={input}
        aria-label="Search saved ideas"
        value={text}
        placeholder="Search saved ideas…"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            setText('')
            input.current?.blur()
          }
        }}
      />
      <button aria-label="Find saved ideas">{text ? <ArrowRight size={16} /> : <kbd>Ctrl K</kbd>}</button>
    </form>
  )
}

type Destination = 'History' | 'Discover' | 'Validate' | 'Compare' | 'Profile'
type HomeProps = {
  ideas: Idea[]
  latest?: Idea
  count: number
  go: (page: Destination) => void
  open: (idea: Idea) => void
}
const actions = [
  ['Discover', 'Explore market data', 'Browse public projects and find gaps worth exploring.', Compass],
  ['Validate', 'Validate my idea', 'Check demand, risk and feasibility against real sources.', BrainCircuit],
  ['Compare', 'Compare versions', 'See how two saved versions score side by side.', GitCompareArrows],
] as const

export function Overview({ ideas, latest, count, go, open }: HomeProps) {
  const stats = [
    [Lightbulb, count, 'Saved ideas'],
    [FileStack, ideas.length, 'Saved versions'],
    [Database, '2,354', 'Public examples'],
    [ChartNoAxesCombined, latest?.score ?? '—', latest ? 'Latest score · ' + latest.verdict : 'Latest score'],
  ] as const
  return (
    <div className="overview">
      <section className="welcome-row">
        <SignalArt />
        <div className="intro">
          <h1>
            Go / No-Go <span>—</span> Your workspace <br />
            for testing ideas
          </h1>
          <p>Your saved ideas and public market signals, in one place.</p>
          <button className="glass" onClick={() => go('Validate')}>
            <Plus size={17} /> New validation
          </button>
        </div>
      </section>
      <h2 className="stats-heading">Workspace overview</h2>
      <section className="stats-grid" aria-label="Workspace overview">
        {stats.map(([Icon, value, label]) => (
          <article key={label}>
            <Icon size={26} strokeWidth={2.25} />
            <strong>{value}</strong>
            <span>{label}</span>
          </article>
        ))}
      </section>
      {latest && <CacheStatus checks={latest.cacheChecks} title="Latest validation cache" />}
      <div className="home-columns">
        <section className="home-panel">
          <h2>Quick launch</h2>
          {actions.map(([page, title, description, Icon]) => (
            <button key={page} className="launch" onClick={() => go(page)}>
              <span>
                <Icon size={19} />
              </span>
              <div>
                <b>{title}</b>
                <small>{description}</small>
              </div>
              <ArrowUpRight size={17} />
            </button>
          ))}
        </section>
        <section className="home-panel recent">
          <div className="section-heading">
            <h2>Recent activity</h2>
            <button className="text-button" onClick={() => go('History')}>
              View history <ArrowRight size={14} />
            </button>
          </div>
          {ideas.slice(0, 3).map((idea) => (
            <button key={idea.id + '-' + idea.version} className="recent-item" onClick={() => open(idea)}>
              <span>
                {idea.decidedAt
                  ? new Date(idea.decidedAt).toLocaleDateString('en-US', {
                      month: 'short',
                      day: 'numeric',
                      year: 'numeric',
                    })
                  : idea.category}{' '}
                · v{idea.version}
                <ArrowUpRight size={17} />
              </span>
              <b>{idea.name}</b>
              <span>
                <em>{idea.verdict}</em>
                {idea.score != null && <strong>{idea.score}/100</strong>}
              </span>
            </button>
          ))}
          {!ideas.length && (
            <div className="empty-recent">
              <NotebookPen size={30} />
              <h3>No saved ideas yet</h3>
              <p>Save a project or run your first validation to see it here.</p>
              <button className="glass" onClick={() => go('Discover')}>
                Find an idea <ArrowUpRight size={16} />
              </button>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

const prompts = [
  [
    'What problem do you want to solve?',
    'Describe the problem…',
    'Students miss deadlines across different course portals.',
  ],
  ['Who experiences this problem?', 'Describe the audience…', 'Students taking multiple courses'],
  [
    'How would your idea help?',
    'Describe the solution…',
    'Bring all deadlines into one calendar with reminders.',
  ],
]
export function IdeaBuilder({
  visible,
  close,
  apply,
  goal,
  hours,
  weeks,
  busy,
  hasDraft,
}: {
  visible: boolean
  close: () => void
  apply: (idea: string, audience: string) => void
  goal: string
  hours: string
  weeks: string
  busy: boolean
  hasDraft: boolean
}) {
  const [answers, setAnswers] = useState<string[]>([])
  const [message, setMessage] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const step = answers.length
  useEffect(() => {
    if (visible && end.current?.parentElement) {
      const box = end.current.parentElement
      box.scrollTop = box.scrollHeight
    }
  }, [step, visible])
  function edit(i: number) {
    setMessage(answers[i])
    setAnswers(answers.slice(0, i))
  }
  return (
    <aside className="builder" aria-label="Idea builder" hidden={!visible}>
      <div className="builder-head">
        <b>
          <NotebookPen size={17} /> Idea builder
        </b>
        <button className="icon-button" aria-label="Close idea builder" onClick={close}>
          <X size={18} />
        </button>
      </div>
      <div className="conversation">
        <div className="bubble">
          Turn a rough idea into a brief you can validate. Start with the problem, then add the audience and
          your solution.
        </div>
        <div className="brief">
          <span>
            <Target size={20} />
          </span>
          <div>
            <b>{goal}</b>
            <small>
              {hours} hrs/week · {weeks} weeks
            </small>
          </div>
        </div>
        {prompts.slice(0, step + 1).map(([prompt], i) => (
          <div key={prompt}>
            <div className="bubble">
              <small>Question {i + 1} of 3</small>
              {prompt}
            </div>
            {i < step && (
              <button
                className="reply"
                title="Edit this answer and start again from here"
                onClick={() => edit(i)}
              >
                {answers[i]} <Pencil size={13} />
              </button>
            )}
          </div>
        ))}
        {step < 3 ? (
          <button className="example" onClick={() => setMessage(prompts[step][2])}>
            <Lightbulb size={15} /> Use an example
          </button>
        ) : (
          <div className="bubble">
            <Check size={16} /> Your brief is ready. Review it before starting validation.
            {hasDraft && <p>This will replace your current validation draft.</p>}
          </div>
        )}
        <div ref={end} />
      </div>
      {step < 3 ? (
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            if (!message.trim()) return
            setAnswers([...answers, message.trim()])
            setMessage('')
          }}
        >
          <input
            aria-label="Idea builder answer"
            placeholder={prompts[step][1]}
            value={message}
            maxLength={step === 1 ? 300 : 800}
            onChange={(e) => setMessage(e.target.value)}
          />
          <button aria-label="Submit answer" disabled={!message.trim()}>
            <Send size={17} />
          </button>
        </form>
      ) : (
        <div className="builder-actions">
          <button
            className="button button-primary"
            disabled={busy}
            onClick={() => {
              apply(answers[0] + '\n' + answers[2], answers[1])
              setAnswers([])
            }}
          >
            Review brief <ArrowRight size={16} />
          </button>
          <button onClick={() => setAnswers([])}>Start over</button>
        </div>
      )}
    </aside>
  )
}
