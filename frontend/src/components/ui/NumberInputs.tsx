import { forwardRef, type ChangeEvent } from 'react'
import { normalizeDecimalInput } from '@/lib/money'
import { Input, type InputProps } from './Input'

type DecimalInputProps = Omit<InputProps, 'value' | 'onChange' | 'type'> & {
  /** Value as a decimal string ("1500.50"), or "" when empty. */
  value: string
  onValueChange: (value: string) => void
}

function makeHandler(places: number, onValueChange: (v: string) => void) {
  return (event: ChangeEvent<HTMLInputElement>) => {
    const raw = event.target.value.replace(/,/g, '')
    if (raw === '') return onValueChange('')
    // Allow a trailing dot while typing ("12.").
    const typing = places > 0 && /^\d+\.$/.test(raw)
    if (typing || normalizeDecimalInput(raw, places) !== null) onValueChange(raw)
  }
}

/** Money field: "Rs" prefix, up to 2 decimals, value stays a string (never a float). */
export const MoneyInput = forwardRef<HTMLInputElement, DecimalInputProps>(function MoneyInput(
  { value, onValueChange, inputClassName, ...props },
  ref,
) {
  return (
    <Input
      ref={ref}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      prefix="Rs"
      value={value}
      onChange={makeHandler(2, onValueChange)}
      inputClassName={`num text-right font-semibold ${inputClassName ?? ''}`}
      {...props}
    />
  )
})

type QtyInputProps = DecimalInputProps & {
  /** Unit short name shown after the number, e.g. "pc", "m", "yd". */
  unit?: string
  /** false for Piece: whole numbers only. */
  allowDecimal?: boolean
}

/** Quantity field: up to 3 decimals for meter/yard, whole numbers when the unit does not allow decimals. */
export const QtyInput = forwardRef<HTMLInputElement, QtyInputProps>(function QtyInput(
  { value, onValueChange, unit, allowDecimal = true, inputClassName, ...props },
  ref,
) {
  return (
    <Input
      ref={ref}
      type="text"
      inputMode={allowDecimal ? 'decimal' : 'numeric'}
      autoComplete="off"
      suffix={unit}
      value={value}
      onChange={makeHandler(allowDecimal ? 3 : 0, onValueChange)}
      inputClassName={`num text-right font-semibold ${inputClassName ?? ''}`}
      {...props}
    />
  )
})
