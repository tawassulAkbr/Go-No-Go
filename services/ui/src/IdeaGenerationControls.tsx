import * as Checkbox from '@radix-ui/react-checkbox'
import { ArrowUpRight, Check } from 'lucide-react'
import { Select } from './ui'
import { projectNiches } from './projectNiches'

export default function IdeaGenerationControls({ niche, setNiche, approved, setApproved, loading, onGenerate }: {
  niche: string
  setNiche: (value: string) => void
  approved: boolean
  setApproved: (value: boolean) => void
  loading: boolean
  onGenerate: () => void
}) {
  return <section className="discover-ai-controls generation-controls" aria-labelledby="generation-title">
    <div className="generation-heading">
      <div><span className="eyebrow">EVIDENCE-GROUNDED IDEAS</span><h2 id="generation-title">Generate from a project niche.</h2><p>Choose a niche in the committed snapshot. General search terms belong in the search field above.</p></div>
    </div>
    <div className="generation-actions">
      <div className="generation-niche"><span className="generation-label">Project niche</span><Select label="Project niche" value={niche} onValueChange={setNiche} options={projectNiches.map(value => ({ value, label: value }))} placeholder="Choose a snapshot niche"/></div>
      <button className="button button-primary" disabled={loading || !approved || !niche} onClick={onGenerate}>{loading ? 'Generating…' : <>Generate ideas <ArrowUpRight size={16}/></>}</button>
    </div>
    <label className="radix-check-label generation-approval"><Checkbox.Root checked={approved} onCheckedChange={value => setApproved(value === true)} aria-label="Approve model-call budget" className="radix-check"><Checkbox.Indicator><Check size={14}/></Checkbox.Indicator></Checkbox.Root> I approve the configured model-call budget for this run.</label>
  </section>
}
