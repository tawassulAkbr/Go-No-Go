import { ChevronDown, Database } from 'lucide-react'
import type { ApiEvent } from './api'

export type Lookup = 'hit' | 'miss' | 'bypass'
export type Checks = Record<string, Lookup>

const names: Record<string, string> = {
  demand: 'Demand',
  competition: 'Competition',
  feasibility: 'Feasibility',
  risk: 'Risk',
}
const labels = { hit: 'Hit', miss: 'Miss', bypass: 'Bypassed' }

export function updateChecks(checks: Checks, event: ApiEvent): Checks {
  const { scope, group } = event.data
  const status = event.type.slice(6)
  if (!event.type.startsWith('cache_') || (status !== 'hit' && status !== 'miss' && status !== 'bypass')) return checks
  // Older scoring events had no scope and only reported hits.
  const layer = scope ?? (event.type === 'cache_hit' ? 'score' : undefined)
  if ((layer !== 'score' && layer !== 'evidence') || typeof group !== 'string' || !Object.hasOwn(names,group)) return checks
  const key = `${layer}.${group}`
  return checks[key] === status ? checks : { ...checks, [key]: status }
}

function Badge({status, count}:{status: Lookup; count?: number}) {
  return <span className={`lookup ${status}`}>
    {count == null ? labels[status] : `${count} ${labels[status]}${count===1 || status==='bypass' ? '' : status==='miss' ? 'es' : 's'}`}
  </span>
}

export function SnapshotCache({status}:{status:Lookup}) {
  return <div className="snapshot-status" role="status">
    <Database size={15}/> Snapshot cache <Badge status={status}/>
    <small>{status==='hit' ? 'Reused the public dataset.' : status==='miss' ? 'Loaded the public dataset.' : 'Used no cache.'}</small>
  </div>
}

export default function CacheStatus({checks, live=false,title='Cache'}:{checks:Checks;live?:boolean;title?:string}) {
  const values=Object.values(checks)
  const count=(status:Lookup)=>values.filter(value=>value===status).length
  if(!values.length) return <div className="cache-report cache-empty">
    <Database size={16}/> {title} <small>{live?'Waiting for lookups…':'No cache data recorded'}</small>
  </div>
  return <details className="cache-report">
    <summary>
      <span className="cache-name"><Database size={16}/> {title}</span>
      <span className="cache-totals" aria-live="polite">
        <Badge status="hit" count={count('hit')}/>
        <Badge status="miss" count={count('miss')}/>
        {count('bypass')>0 && <Badge status="bypass" count={count('bypass')}/>}
      </span>
      <ChevronDown size={16}/>
    </summary>
    <div className="cache-details">
      {(['evidence','score'] as const).map(scope=>{
        const groups = Object.keys(names).filter(g=>checks[scope+'.'+g])
        if (!groups.length) return null
        return <section key={scope}>
          <b>{scope==='evidence'?'Evidence search':'Saved scoring steps'}</b>
          {groups.map(group=><div key={group}>
            {scope==='evidence' && group==='feasibility' ? 'Original idea' : names[group]}
            <Badge status={checks[scope+'.'+group]}/>
          </div>)}
        </section>
      })}
    </div>
    <small>Latest lookup per step. A hit reused a saved result. A miss found no match.
      {count('bypass')>0 && ' Bypassed means the cache was unavailable or disabled.'}
    </small>
  </details>
}
