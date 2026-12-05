import { CalendarClock } from 'lucide-react'
import { useState } from 'react'
import { Input } from '@/components/ui'
import type { Range } from '../api'
import { isoDate, PRESET_LABELS, presetRange, rangeLabel, type RangePreset } from '../ranges'
import { Toggle } from './Toggle'

/** Preset buttons (today, this month, ...) plus custom from / to dates. */
export function RangePicker({ value, onChange }: { value: Range; onChange: (range: Range) => void }) {
  const today = isoDate(new Date())
  const [preset, setPreset] = useState<RangePreset | 'custom'>('month')
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-end gap-3">
        <Toggle
          label="Period"
          value={preset}
          onChange={(p) => {
            setPreset(p)
            if (p !== 'custom') onChange(presetRange(p))
          }}
          options={[
            ...(Object.keys(PRESET_LABELS) as RangePreset[]).map((p) => ({
              value: p,
              label: PRESET_LABELS[p],
            })),
            { value: 'custom' as const, label: 'Custom' },
          ]}
        />
        {preset === 'custom' && (
          <div className="flex flex-wrap gap-2">
            <Input
              type="date"
              label="From"
              value={value.from}
              max={value.to}
              onChange={(e) => e.target.value && onChange({ ...value, from: e.target.value })}
              className="w-44"
            />
            <Input
              type="date"
              label="To"
              value={value.to}
              min={value.from}
              max={today}
              onChange={(e) => e.target.value && onChange({ ...value, to: e.target.value })}
              className="w-44"
            />
          </div>
        )}
      </div>
      <p className="flex items-center gap-2 text-sm text-muted" data-testid="range-label">
        <CalendarClock className="size-4 shrink-0" aria-hidden />
        {rangeLabel(value)}
      </p>
    </div>
  )
}
