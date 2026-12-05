import { useSearchParams } from 'react-router'
import { useState } from 'react'
import { useCurrentUser } from '@/features/auth/useMe'
import { cn } from '@/lib/cn'
import { roleAtLeast } from '@/lib/types'
import type { Scope } from '../api'
import { Toggle } from '../components/Toggle'
import { ControlTab } from '../tabs/ControlTab'
import { DailyTab } from '../tabs/DailyTab'
import { ProfitTab } from '../tabs/ProfitTab'
import { UdhaarTab } from '../tabs/UdhaarTab'

type Tab = 'daily' | 'udhaar' | 'profit' | 'control'

const TABS: { value: Tab; label: string; owner?: boolean }[] = [
  { value: 'daily', label: 'Daily' },
  { value: 'udhaar', label: 'Udhaar' },
  { value: 'profit', label: 'Profit', owner: true },
  { value: 'control', label: 'Voids & adjustments', owner: true },
]

export default function ReportsPage() {
  const me = useCurrentUser()
  const isOwner = roleAtLeast(me.role, 'owner')
  const tabs = TABS.filter((t) => !t.owner || isOwner)
  const [params, setParams] = useSearchParams()
  const asked = params.get('tab') as Tab | null
  const tab: Tab = tabs.some((t) => t.value === asked) ? (asked as Tab) : 'daily'
  const [scope, setScope] = useState<Scope>('branch')

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-accent-text">{me.store.name}</p>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Reports</h1>
        </div>
        {me.branches.length > 1 && (
          <Toggle
            label="Branches"
            value={scope}
            onChange={setScope}
            options={[
              { value: 'branch', label: 'This branch' },
              { value: 'all', label: 'All branches' },
            ]}
          />
        )}
      </div>

      <div role="tablist" aria-label="Report" className="flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map((t) => (
          <button
            key={t.value}
            type="button"
            role="tab"
            aria-selected={tab === t.value}
            onClick={() => setParams({ tab: t.value }, { replace: true })}
            className={cn(
              '-mb-px h-11 shrink-0 border-b-2 px-4 text-sm font-semibold',
              tab === t.value ? 'border-thread text-text' : 'border-transparent text-muted hover:text-text',
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'daily' && <DailyTab scope={scope} />}
      {tab === 'udhaar' && <UdhaarTab scope={scope} />}
      {tab === 'profit' && isOwner && <ProfitTab scope={scope} />}
      {tab === 'control' && isOwner && <ControlTab scope={scope} />}
    </div>
  )
}
