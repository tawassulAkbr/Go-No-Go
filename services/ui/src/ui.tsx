import type { InputHTMLAttributes, ReactNode } from 'react'
import { m, type HTMLMotionProps } from 'motion/react'
import { useAppReducedMotion } from './appearance'
import { ArrowUpRight, ChevronDown, Inbox } from 'lucide-react'
import * as Tooltip from '@radix-ui/react-tooltip'
import * as RadixSelect from '@radix-ui/react-select'
import { listMotion } from './motion'

export function Button({ children, className = '', ...props }: HTMLMotionProps<'button'>) {
  const reduced = useAppReducedMotion()
  return <m.button whileHover={reduced ? undefined : { y: -2 }} whileTap={reduced ? undefined : { scale: .98 }} className={`button ${className}`} {...props}>{children}</m.button>
}
export function Input(props: InputHTMLAttributes<HTMLInputElement>) { return <input {...props}/> }
export function Select({ value, onValueChange, options, label, placeholder }: { value: string; onValueChange: (value: string) => void; options: Array<string | { value: string; label: string }>; label: string; placeholder?: string }) { return <RadixSelect.Root value={value} onValueChange={onValueChange}><RadixSelect.Trigger aria-label={label} className="radix-select-trigger"><RadixSelect.Value placeholder={placeholder}/><RadixSelect.Icon><ChevronDown size={15}/></RadixSelect.Icon></RadixSelect.Trigger><RadixSelect.Portal><RadixSelect.Content className="radix-select-content" position="popper"><RadixSelect.Viewport>{options.map(option => { const item = typeof option === 'string' ? { value: option, label: option } : option; return <RadixSelect.Item className="radix-select-item" key={item.value} value={item.value}><RadixSelect.ItemText>{item.label}</RadixSelect.ItemText></RadixSelect.Item> })}</RadixSelect.Viewport></RadixSelect.Content></RadixSelect.Portal></RadixSelect.Root> }
export function Card({ children, className = '' }: { children: ReactNode; className?: string }) { const reduced = useAppReducedMotion(); return <m.section whileHover={reduced ? undefined : { y: -2 }} className={`panel ${className}`}>{children}</m.section> }
export function Badge({ verdict }: { verdict: string }) { return <span className={`verdict-pill ${verdict === 'GO' ? 'go' : verdict === 'PIVOT' ? 'pivot' : verdict === 'NO-GO' ? 'nogo' : 'evidence'}`}>{verdict}</span> }
export function PageHeader({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) { return <div className="page-title"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="page-subtitle">{subtitle}</p></div> }
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) { return <div className="empty-state"><Inbox size={24}/><b>{title}</b>{children}</div> }
export function Skeleton({ className = '' }: { className?: string }) { return <div aria-hidden="true" className={`skeleton ${className}`}/> }
export function Table({ children, className = '' }: { children: ReactNode; className?: string }) { const reduced = useAppReducedMotion(); return <m.div className={`panel history-table ${className}`} role="table" variants={reduced ? undefined : listMotion} initial={reduced ? false : 'hidden'} animate={reduced ? undefined : 'show'}>{children}</m.div> }
export function SidebarItem({ children, active, onClick, title }: { children: ReactNode; active: boolean; onClick: () => void; title: string }) { const reduced = useAppReducedMotion(); return <Tooltip.Provider delayDuration={250}><Tooltip.Root><Tooltip.Trigger asChild><button className={`nav-item ${active ? 'active' : ''}`} title={title} aria-current={active ? 'page' : undefined} onClick={onClick}>{active && <m.span layoutId={reduced ? undefined : 'active-nav'} className="nav-active-pill"/>}<span className="nav-content">{children}</span><ArrowUpRight className="nav-active-arrow" size={14}/></button></Tooltip.Trigger><Tooltip.Portal><Tooltip.Content side="right" sideOffset={12} className="sidebar-tooltip">{title}</Tooltip.Content></Tooltip.Portal></Tooltip.Root></Tooltip.Provider> }
