import { useState, type FormEvent } from 'react'
import { m } from 'motion/react'
import {
  ArrowRight,
  Eye,
  EyeOff,
  Moon,
  Sun,
  Radar,
  BrainCircuit,
  ListChecks,
  LockKeyhole,
} from 'lucide-react'
import { Button, Input } from './ui'
import { useAppReducedMotion } from './appearance'

type AuthScreenProps = {
  mode: 'login' | 'signup'
  setMode: (mode: 'login' | 'signup') => void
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

import { Mark, SignalArt } from './Workspace'

export default function AuthScreen({
  mode,
  setMode,
  email,
  setEmail,
  password,
  setPassword,
  skills,
  setSkills,
  interests,
  setInterests,
  theme,
  toggleTheme,
  error,
  loading,
  onSubmit,
}: AuthScreenProps) {
  const [showPassword, setShowPassword] = useState(false)
  const reducedMotion = useAppReducedMotion()

  const login = mode === 'login'
  return (
    <div className="auth-wrap">
      <header className="auth-top">
        <div className="brand">
          <Mark />
          Go / No-Go
        </div>
        <button
          type="button"
          className="theme-toggle"
          aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
          onClick={toggleTheme}
        >
          {theme === 'light' ? <Moon size={19} /> : <Sun size={19} />}
        </button>
      </header>
      <div className="auth-layout">
        <section className="auth-stage" aria-label="Go / No-Go introduction">
          <div className="stage-illustration">
            <SignalArt />
            <div className="stage-copy">
              <h2>
                Is your idea
                <br />
                worth building?
              </h2>
              <p>Check the evidence, weigh the risks and see what fits your time and skills.</p>
            </div>
          </div>
          <div className="journey">
            <div>
              <Radar />
              <b>Discover</b>
              <span>Explore 2,354 projects</span>
            </div>
            <div>
              <BrainCircuit />
              <b>Validate</b>
              <span>Test six dimensions</span>
            </div>
            <div>
              <ListChecks />
              <b>Decide</b>
              <span>Review the verdict</span>
            </div>
          </div>
        </section>
        <section className="auth-desk" aria-label="Account access">
          <m.div
            key={mode}
            initial={reducedMotion ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.24 }}
          >
            <form className="auth-card" onSubmit={onSubmit}>
              <div className="auth-form-heading">
                <h1>{login ? 'Welcome back' : 'Create your account'}</h1>
                <p>
                  {login
                    ? 'Sign in to your Go / No-Go workspace.'
                    : 'Tell us a little about the projects you want to build.'}
                </p>
              </div>

              <div className="auth-form-grid">
                <label htmlFor="auth-email">
                  Email address
                  <Input
                    id="auth-email"
                    required
                    type="email"
                    maxLength={254}
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    autoComplete="email"
                    placeholder="you@example.com"
                  />
                </label>
                <label htmlFor="auth-password">
                  Password
                  <span className="password-field">
                    <Input
                      id="auth-password"
                      required
                      minLength={8}
                      maxLength={256}
                      type={showPassword ? 'text' : 'password'}
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                      placeholder="At least 8 characters"
                    />
                    <button
                      type="button"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPassword((value) => !value)}
                    >
                      {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                    </button>
                  </span>
                </label>
              </div>

              {!login && (
                <div className="auth-form-grid">
                  <label htmlFor="auth-skills">
                    Your skills <small>Separate with commas</small>
                    <Input
                      id="auth-skills"
                      required
                      minLength={2}
                      maxLength={240}
                      value={skills}
                      onChange={(event) => setSkills(event.target.value)}
                      placeholder="Python, design, research"
                    />
                  </label>
                  <label htmlFor="auth-interests">
                    Interests <small>Optional</small>
                    <Input
                      id="auth-interests"
                      maxLength={240}
                      value={interests}
                      onChange={(event) => setInterests(event.target.value)}
                      placeholder="Education, climate, productivity"
                    />
                  </label>
                </div>
              )}
              {error && (
                <p className="auth-error" role="alert">
                  {error}
                </p>
              )}
              <Button className="button-primary auth-submit" type="submit" disabled={loading}>
                <span>{loading ? 'Connecting…' : mode === 'login' ? 'Sign in' : 'Create account'}</span>
                {loading ? <span className="spinner light" aria-hidden="true" /> : <ArrowRight size={18} />}
              </Button>
              <p className="auth-switch">
                {login ? 'New to Go / No-Go?' : 'Already have an account?'}{' '}
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => {
                    setShowPassword(false)
                    setMode(login ? 'signup' : 'login')
                  }}
                >
                  {login ? 'Create an account' : 'Sign in'}
                </button>
              </p>
            </form>
          </m.div>
        </section>
      </div>
      <footer className="auth-foot">
        <LockKeyhole size={13} /> Your ideas and decisions stay private to your account.
      </footer>
    </div>
  )
}
