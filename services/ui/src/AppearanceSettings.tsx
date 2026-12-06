import { Check, Monitor, Moon, Sun } from 'lucide-react'

export type ThemePreference = 'light' | 'dark' | 'system'

const choices = [
  { value: 'light', label: 'Light', icon: Sun },
  { value: 'dark', label: 'Dark', icon: Moon },
  { value: 'system', label: 'System', icon: Monitor },
] as const

export default function AppearanceSettings({ theme, setTheme, reduceMotion, setReduceMotion }: {
  theme: ThemePreference
  setTheme: (value: ThemePreference) => void
  reduceMotion: boolean
  setReduceMotion: (value: boolean) => void
}) {
  return <section className="appearance-card" aria-labelledby="appearance-title">
    <div className="appearance-card-head"><span className="appearance-index">DISPLAY / 01</span><h3 id="appearance-title">Make the desk yours.</h3><p>These choices are saved in this browser.</p></div>
    <fieldset className="appearance-fieldset">
      <legend>Color theme</legend>
      <div className="appearance-choices">
        {choices.map(({ value, label, icon: Icon }) => <label className={`appearance-choice ${theme === value ? 'selected' : ''}`} key={value}>
          <input type="radio" name="appearance-theme" value={value} checked={theme === value} onChange={() => setTheme(value)}/>
          <Icon size={19} aria-hidden="true"/>
          <span>{label}</span>
          {theme === value && <Check size={15} className="appearance-check" aria-hidden="true"/>}
        </label>)}
      </div>
      <p className="appearance-help">System follows your device setting as it changes.</p>
    </fieldset>
    <label className="appearance-motion">
      <span><b>Reduce motion</b><small>Pause decorative loops and simplify transitions.</small></span>
      <input type="checkbox" checked={reduceMotion} onChange={event => setReduceMotion(event.target.checked)}/>
      <span className="appearance-switch" aria-hidden="true"/>
    </label>
  </section>
}
