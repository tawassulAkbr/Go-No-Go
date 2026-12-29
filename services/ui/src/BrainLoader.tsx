import { Lightbulb } from 'lucide-react'
import type { ApiEvent } from './api'

const folds = [
  'M172 105 C156 121 136 106 137 91 M130 121 Q142 114 151 114',
  'M115 113 C113 134 130 142 143 140 Q164 137 164 157',
  'M95 131 Q94 154 112 159 Q127 162 128 180',
  'M102 190 Q103 176 114 174 M144 162 C143 186 166 177 172 192',
  'M121 204 Q139 211 146 194 M150 85 Q163 80 172 91',
]
const signals = [
  'M157 85Q136 55 93 48',
  'M181 82V27',
  'M213 87Q222 55 269 48',
  'M105 153Q80 154 59 126',
  'M256 153Q280 154 301 126',
]
const lights = [
  [88, 41],
  [181, 24],
  [274, 41],
  [49, 115],
  [311, 115],
]
export default function BrainLoader({ events }: { events: ApiEvent[] }) {
  const current = [...events]
    .reverse()
    .find((event) => event.type === 'agent_started' || event.type === 'tool_call')
  const label = String(current?.data.agent || current?.data.tool || '').replace(/[_-]+/g, ' ')
  return (
    <div className="thinking" role="status" aria-live="polite">
      <svg viewBox="0 0 362 248" className="thought" aria-hidden="true">
        {signals.map((path, i) => (
          <g key={path} className={'bulb bulb-' + i}>
            <path d={path} className="wire" />
            <path d={path} className="pulse" pathLength="100" />
            <g transform={`translate(${lights[i][0]} ${lights[i][1]})`}>
              <circle r="21" />
              <Lightbulb x="-12" y="-12" size={24} strokeWidth="1.8" />
            </g>
          </g>
        ))}
        {[0, 1].map((side) => (
          <g key={side} transform={side ? 'translate(362 0) scale(-1 1)' : ''} className="cortex">
            <path
              className="lobe"
              d="M174 84 C168 60 133 58 124 81 C108 78 92 94 93 113 C73 121 69 147 81 164 C76 186 90 206 113 207 C126 234 167 235 174 211Z"
            />
            {folds.map((d) => (
              <path key={d} d={d} />
            ))}
            {[
              [137, 91],
              [130, 121],
              [164, 157],
              [128, 180],
              [146, 194],
            ].map(([x, y]) => (
              <circle key={x} cx={x} cy={y} r="4" />
            ))}
          </g>
        ))}
      </svg>
      <h2>
        Validating your idea<span className="dots">…</span>
      </h2>
      <p>{label ? 'Current step · ' + label : 'Waiting for the first update from the verdict engine.'}</p>
    </div>
  )
}
