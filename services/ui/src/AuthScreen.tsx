import { useState, type FormEvent } from 'react'
import { m } from 'motion/react'
import { ArrowRight, ArrowUpRight, Check, Eye, EyeOff, Fingerprint, Moon, ShieldCheck, Sun } from 'lucide-react'
import { Button, Input } from './ui'
import { useAppReducedMotion } from './appearance'

type AuthScreenProps = {
  mode: 'login' | 'signup'
  setMode: (mode: 'login' | 'signup') => void
  name: string
  setName: (value: string) => void
  email: string
  setEmail: (value: string) => void
  password: string
  setPassword: (value: string) => void
  skills: string
  setSkills: (value: string) => void
  interests: string
  setInterests: (value: string) => void
  theme: 'light' | 'dark'
  toggleTheme: () => void
  error: string
  loading: boolean
  onSubmit: (event: FormEvent) => void
}

const journey = [
  { number: '01', title: 'Source', detail: 'Find the record' },
  { number: '02', title: 'Test', detail: 'Apply the gates' },
  { number: '03', title: 'Decide', detail: 'See the verdict' },
]

export default function AuthScreen({
  mode, setMode, name, setName, email, setEmail, password, setPassword,
  skills, setSkills, interests, setInterests, theme, toggleTheme, error,
  loading, onSubmit,
}: AuthScreenProps) {
  const [showPassword, setShowPassword] = useState(false)
  const reducedMotion = useAppReducedMotion()

  return <div className="auth-wrap auth-experience">
    <section className="auth-stage" aria-label="Go / No-Go introduction">
      <div className="auth-stage-head">
        <div className="brand auth-brand">
          <span className="brand-mark">g</span>
          <span className="brand-name">go / no-go<small>EVIDENCE ENGINE</small></span>
        </div>
        <span className="auth-stage-code">THE DECISION ROOM <span>／</span> M11</span>
      </div>

      <m.div className="auth-stage-main" initial={reducedMotion ? false : { opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .38 }}>
        <span className="auth-stage-kicker"><span/> BUILT FOR IDEAS THAT NEED AN ANSWER</span>
        <h2>Make a call.<br/><em>Show your work.</em></h2>
        <p>Discover a direction. Test an idea. Trace every decision back to evidence and the rules that applied.</p>
        <div className="auth-stage-ribbon"><ShieldCheck size={18}/> A verdict made by code, with sources you can inspect. <ArrowUpRight size={18}/></div>
      </m.div>

      <div className="auth-stage-bottom">
        <div className="auth-journey" aria-label="How Go / No-Go works">
          {journey.map((step, index) => <div className="auth-journey-step" key={step.number}>
            <span>{step.number}</span>
            <strong>{step.title}</strong>
            <small>{step.detail}</small>
            {index < journey.length - 1 && <ArrowRight size={18} aria-hidden="true"/>}
          </div>)}
        </div>
        <m.div className="auth-seal" aria-hidden="true" animate={reducedMotion ? undefined : { rotate: 360 }} transition={{ duration: 50, repeat: Infinity, ease: 'linear' }}>
          <span>GO</span><Fingerprint size={27}/><span>NO-GO</span>
        </m.div>
      </div>
    </section>

    <section className="auth-desk" aria-label="Account access">
      <header className="auth-desk-head">
        <span>YOUR PRIVATE WORKSPACE <span>／</span> ACCESS</span>
        <button type="button" className="theme-toggle auth-theme" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={toggleTheme}>
          {theme === 'light' ? <Moon size={20}/> : <Sun size={20}/>}
        </button>
      </header>

      <div className="auth-desk-body">
        <div className="auth-mode-switch">
          <span>{mode === 'login' ? '01 / SIGN IN' : '02 / NEW ACCOUNT'}</span>
          <button type="button" onClick={() => setMode(mode === 'login' ? 'signup' : 'login')}>
            {mode === 'login' ? 'Create an account' : 'Sign in'} <ArrowUpRight size={16}/>
          </button>
        </div>

        <m.div key={mode} initial={reducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .28 }}>
          <form className="auth-card" onSubmit={onSubmit}>
            <div className="auth-form-heading">
              <span className="auth-form-index">{mode === 'login' ? 'WELCOME BACK' : 'BEGIN HERE'}</span>
              <h1>{mode === 'login' ? <>Access your<br/><em>decision desk.</em></> : <>Start your<br/><em>evidence trail.</em></>}</h1>
              <p>{mode === 'login' ? 'Your ideas, sources, and verdicts are waiting.' : 'Create a private place for ideas and the evidence behind them.'}</p>
            </div>

            {mode === 'signup' && <div className="auth-form-grid">
              <label htmlFor="auth-name">Your name
                <Input id="auth-name" required minLength={2} maxLength={80} value={name} onChange={event => setName(event.target.value)} placeholder="Your name"/>
              </label>
              <label htmlFor="auth-skills">Your skills, comma separated
                <Input id="auth-skills" required minLength={2} maxLength={240} value={skills} onChange={event => setSkills(event.target.value)} placeholder="Python, design, research"/>
              </label>
              <label htmlFor="auth-interests">Interests, comma separated
                <Input id="auth-interests" maxLength={240} value={interests} onChange={event => setInterests(event.target.value)} placeholder="Education, climate, productivity"/>
              </label>
            </div>}

            <div className="auth-form-grid">
              <label htmlFor="auth-email">Email address
                <Input id="auth-email" required type="email" maxLength={254} value={email} onChange={event => setEmail(event.target.value)} autoComplete="email" placeholder="you@example.com"/>
              </label>
              <label htmlFor="auth-password">Password
                <span className="password-field">
                  <Input id="auth-password" required minLength={8} maxLength={256} type={showPassword ? 'text' : 'password'} value={password} onChange={event => setPassword(event.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder="At least 8 characters"/>
                  <button type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(value => !value)}>
                    {showPassword ? <EyeOff size={18}/> : <Eye size={18}/>}
                  </button>
                </span>
              </label>
            </div>

            {error && <p className="auth-error" role="alert">{error}</p>}
            <Button className="button-primary auth-submit" type="submit" disabled={loading}>
              <span>{loading ? 'Connecting…' : mode === 'login' ? 'Sign in' : 'Create account'}</span>
              {loading ? <span className="spinner light" aria-hidden="true"/> : <ArrowUpRight size={19}/>}
            </Button>
            <p className="auth-form-foot"><Check size={14}/> Account details stay private to your workspace.</p>
          </form>
        </m.div>
      </div>

      <footer className="auth-desk-foot"><span>GO / NO-GO</span><span>IDEAS WITH REASONS, NOT GUESSES</span></footer>
    </section>
  </div>
}
