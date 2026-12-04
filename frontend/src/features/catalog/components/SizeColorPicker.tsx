import { Plus, X } from 'lucide-react'
import { useId, useState, type KeyboardEvent } from 'react'
import { Select } from '@/components/ui'
import { cn } from '@/lib/cn'
import type { Color, SizeSet } from '@/lib/types'
import { addUnique } from '../grid'

function AddInput({
  placeholder,
  onAdd,
  suggestions,
  label,
}: {
  placeholder: string
  onAdd: (value: string) => void
  suggestions?: string[]
  label: string
}) {
  const [value, setValue] = useState('')
  const listId = useId()
  const add = () => {
    if (value.trim()) onAdd(value)
    setValue('')
  }
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      add()
    }
  }
  return (
    <div className="flex gap-2">
      <input
        aria-label={label}
        list={suggestions ? listId : undefined}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={onKey}
        placeholder={placeholder}
        className="h-10 min-w-0 flex-1 rounded-xl border border-line bg-surface px-3 text-sm outline-none focus:border-thread focus:ring-2 focus:ring-thread/25"
      />
      {suggestions && (
        <datalist id={listId}>
          {suggestions.map((s) => (
            <option key={s} value={s} />
          ))}
        </datalist>
      )}
      <button
        type="button"
        onClick={add}
        className="grid size-10 place-items-center rounded-xl border border-line bg-surface hover:bg-surface-2"
        aria-label={`Add ${label.toLowerCase()}`}
      >
        <Plus className="size-4" />
      </button>
    </div>
  )
}

function Chip({
  label,
  on,
  onClick,
  removable,
}: {
  label: string
  on: boolean
  onClick: () => void
  removable?: boolean
}) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={on}
      onClick={onClick}
      className={cn(
        'inline-flex h-9 items-center gap-1.5 rounded-full border px-3.5 text-sm font-semibold transition-colors',
        on
          ? 'border-thread bg-thread-light text-thread-dark'
          : 'border-line bg-surface text-muted hover:bg-surface-2',
      )}
    >
      {label}
      {removable && on && <X className="size-3.5" aria-hidden />}
    </button>
  )
}

type SizesProps = {
  sizeSets: SizeSet[]
  setId: string
  onSetChange: (id: string) => void
  value: string[]
  onChange: (sizes: string[]) => void
  label: string
}

/** Multi-select sizes from a size set, plus custom sizes. Keeps the set's order. */
export function SizePicker({ sizeSets, setId, onSetChange, value, onChange, label }: SizesProps) {
  const set = sizeSets.find((s) => String(s.id) === setId)
  const setValues = set?.values ?? []
  const custom = value.filter((v) => !setValues.some((s) => s.toLowerCase() === v.toLowerCase()))

  const ordered = (list: string[]) => [
    ...setValues.filter((s) => list.includes(s)),
    ...list.filter((v) => !setValues.includes(v)),
  ]
  const toggle = (size: string) =>
    onChange(ordered(value.includes(size) ? value.filter((v) => v !== size) : [...value, size]))

  return (
    <div className="space-y-3">
      <Select
        label={`${label} set`}
        value={setId}
        onChange={(e) => onSetChange(e.target.value)}
        options={[
          { value: '', label: 'No set — type sizes below' },
          ...sizeSets.filter((s) => s.is_active).map((s) => ({ value: String(s.id), label: s.name })),
        ]}
      />
      {setValues.length > 0 && (
        <div className="flex flex-wrap gap-2" aria-label={`${label}s`}>
          {setValues.map((size) => (
            <Chip key={size} label={size} on={value.includes(size)} onClick={() => toggle(size)} />
          ))}
          <button
            type="button"
            onClick={() => onChange(ordered([...new Set([...value, ...setValues])]))}
            className="h-9 rounded-full px-3 text-sm font-semibold text-accent-text hover:underline"
          >
            All
          </button>
        </div>
      )}
      {custom.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {custom.map((size) => (
            <Chip key={size} label={size} on removable onClick={() => toggle(size)} />
          ))}
        </div>
      )}
      <AddInput
        label={`Custom ${label.toLowerCase()}`}
        placeholder={`Add another ${label.toLowerCase()}, e.g. 44`}
        onAdd={(v) => onChange(ordered(addUnique(value, v)))}
      />
    </div>
  )
}

/** Colors: suggestions from the store list, any new name allowed. */
export function ColorPicker({
  colors,
  value,
  onChange,
}: {
  colors: Color[]
  value: string[]
  onChange: (colors: string[]) => void
}) {
  const add = (raw: string) => {
    const known = colors.find((c) => c.name.toLowerCase() === raw.trim().toLowerCase())
    onChange(addUnique(value, known ? known.name : raw))
  }
  const quick = colors
    .filter((c) => !value.some((v) => v.toLowerCase() === c.name.toLowerCase()))
    .slice(0, 12)
  return (
    <div className="space-y-3">
      {value.length > 0 && (
        <div className="flex flex-wrap gap-2" aria-label="Chosen colors">
          {value.map((color) => (
            <Chip
              key={color}
              label={color}
              on
              removable
              onClick={() => onChange(value.filter((v) => v !== color))}
            />
          ))}
        </div>
      )}
      <AddInput
        label="Color"
        placeholder="Type a color and press Enter"
        suggestions={colors.map((c) => c.name)}
        onAdd={add}
      />
      {quick.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {quick.map((c) => (
            <Chip key={c.id} label={c.name} on={false} onClick={() => add(c.name)} />
          ))}
        </div>
      )}
    </div>
  )
}
