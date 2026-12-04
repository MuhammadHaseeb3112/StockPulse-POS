import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Button } from './Button'
import { MoneyInput, QtyInput } from './NumberInputs'

function MoneyHarness({ onChange }: { onChange: (v: string) => void }) {
  const [value, setValue] = useState('')
  return (
    <MoneyInput
      label="Price"
      value={value}
      onValueChange={(v) => {
        setValue(v)
        onChange(v)
      }}
    />
  )
}

function QtyHarness({ allowDecimal }: { allowDecimal: boolean }) {
  const [value, setValue] = useState('')
  return <QtyInput label="Qty" unit="m" allowDecimal={allowDecimal} value={value} onValueChange={setValue} />
}

describe('Button', () => {
  it('is disabled and busy while loading', () => {
    const onClick = vi.fn()
    render(
      <Button loading onClick={onClick}>
        Save
      </Button>,
    )
    const button = screen.getByRole('button', { name: /save/i })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
  })
})

describe('MoneyInput', () => {
  it('keeps the value as a string and blocks a third decimal', () => {
    const onChange = vi.fn()
    render(<MoneyHarness onChange={onChange} />)
    const input = screen.getByLabelText('Price')
    fireEvent.change(input, { target: { value: '1500.5' } })
    expect(input).toHaveValue('1500.5')
    fireEvent.change(input, { target: { value: '1500.555' } })
    expect(input).toHaveValue('1500.5')
    fireEvent.change(input, { target: { value: 'abc' } })
    expect(input).toHaveValue('1500.5')
    expect(onChange).toHaveBeenLastCalledWith('1500.5')
  })
})

describe('QtyInput', () => {
  it('allows meters with decimals', () => {
    render(<QtyHarness allowDecimal />)
    const input = screen.getByLabelText('Qty')
    fireEvent.change(input, { target: { value: '2.5' } })
    expect(input).toHaveValue('2.5')
  })

  it('allows only whole numbers for pieces', () => {
    render(<QtyHarness allowDecimal={false} />)
    const input = screen.getByLabelText('Qty')
    fireEvent.change(input, { target: { value: '3' } })
    fireEvent.change(input, { target: { value: '3.5' } })
    expect(input).toHaveValue('3')
  })
})
