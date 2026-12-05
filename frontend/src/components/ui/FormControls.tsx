import * as RadixSwitch from '@radix-ui/react-switch'
import { ChevronDown } from 'lucide-react'
import {
  forwardRef,
  useId,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react'
import { cn } from '@/lib/cn'

function FieldShell({
  id,
  label,
  hint,
  error,
  className,
  children,
}: {
  id: string
  label?: string
  hint?: string
  error?: string
  className?: string
  children: ReactNode
}) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      {label && (
        <label htmlFor={id} className="text-sm font-semibold text-text">
          {label}
        </label>
      )}
      {children}
      {error ? (
        <p id={`${id}-error`} className="text-sm text-maroon dark:text-red-300">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

const controlClass = (error?: string) =>
  cn(
    'w-full rounded-xl border bg-surface px-3 text-base text-text outline-none transition-colors',
    'focus:border-thread focus:ring-2 focus:ring-thread/25 disabled:cursor-not-allowed disabled:opacity-60',
    error ? 'border-maroon' : 'border-line',
  )

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & {
  label?: string
  hint?: string
  error?: string
  options: { value: string; label: string }[]
}

/** Native select: fast, works with keyboard and on phones. */
export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { label, hint, error, options, className, id, ...props },
  ref,
) {
  const autoId = useId()
  const selectId = id ?? autoId
  return (
    <FieldShell id={selectId} label={label} hint={hint} error={error} className={className}>
      <div className="relative">
        <select
          ref={ref}
          id={selectId}
          aria-invalid={error ? true : undefined}
          className={cn(controlClass(error), 'h-11 appearance-none pr-9')}
          {...props}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted"
          aria-hidden
        />
      </div>
    </FieldShell>
  )
})

type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label?: string
  hint?: string
  error?: string
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { label, hint, error, className, id, rows = 3, ...props },
  ref,
) {
  const autoId = useId()
  const areaId = id ?? autoId
  return (
    <FieldShell id={areaId} label={label} hint={hint} error={error} className={className}>
      <textarea
        ref={ref}
        id={areaId}
        rows={rows}
        aria-invalid={error ? true : undefined}
        className={cn(controlClass(error), 'py-2.5')}
        {...props}
      />
    </FieldShell>
  )
})

type SwitchProps = {
  label: string
  description?: string
  checked: boolean
  onCheckedChange: (checked: boolean) => void
  disabled?: boolean
  className?: string
}

/** On/off setting row with a label and a short explanation. */
export function Switch({ label, description, checked, onCheckedChange, disabled, className }: SwitchProps) {
  const id = useId()
  return (
    <div className={cn('flex items-start justify-between gap-4 py-3', className)}>
      <label htmlFor={id} className="flex-1 cursor-pointer">
        <span className="block text-sm font-semibold">{label}</span>
        {description && <span className="mt-0.5 block text-sm text-muted">{description}</span>}
      </label>
      <RadixSwitch.Root
        id={id}
        checked={checked}
        onCheckedChange={onCheckedChange}
        disabled={disabled}
        className={cn(
          // The switch looks 28px tall, but its tap area is 44px (before: layer) for fingers on phones.
          'relative mt-0.5 h-7 w-12 shrink-0 rounded-full border border-line bg-surface-2 transition-colors',
          "before:absolute before:-inset-x-1 before:-inset-y-2 before:content-['']",
          'disabled:opacity-50 data-[state=checked]:border-fern data-[state=checked]:bg-fern',
        )}
      >
        <RadixSwitch.Thumb className="block size-5 translate-x-1 rounded-full bg-chalk shadow transition-transform data-[state=checked]:translate-x-6" />
      </RadixSwitch.Root>
    </div>
  )
}

type CheckboxGroupProps<T extends string | number> = {
  label: string
  options: { value: T; label: string }[]
  value: T[]
  onChange: (value: T[]) => void
  error?: string
  disabled?: boolean
}

/** Multi-choice as tappable chips (e.g. branches of a cashier). */
export function ChipGroup<T extends string | number>({
  label,
  options,
  value,
  onChange,
  error,
  disabled,
}: CheckboxGroupProps<T>) {
  const toggle = (item: T) =>
    onChange(value.includes(item) ? value.filter((v) => v !== item) : [...value, item])
  return (
    <fieldset className="flex flex-col gap-1.5" disabled={disabled}>
      <legend className="mb-1.5 text-sm font-semibold">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => {
          const on = value.includes(option.value)
          return (
            <button
              key={String(option.value)}
              type="button"
              role="checkbox"
              aria-checked={on}
              onClick={() => toggle(option.value)}
              className={cn(
                'h-10 rounded-full border px-4 text-sm font-semibold transition-colors',
                on ? 'border-thread bg-thread-light text-thread-dark' : 'border-line bg-surface text-muted',
                'disabled:opacity-50 dark:data-[on=true]:text-thread',
              )}
              data-on={on}
            >
              {option.label}
            </button>
          )
        })}
      </div>
      {error && <p className="text-sm text-maroon dark:text-red-300">{error}</p>}
    </fieldset>
  )
}
