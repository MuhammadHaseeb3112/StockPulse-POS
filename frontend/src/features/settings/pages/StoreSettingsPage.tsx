import { Save } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Button, Card, Input, Select, Spinner, Switch, Textarea, toast } from '@/components/ui'
import { useCurrentUser } from '@/features/auth/useMe'
import { errorMessage, fieldError } from '@/lib/errors'
import { normalizeDecimalInput } from '@/lib/money'
import type { Store } from '@/lib/types'
import { useStore, useUpdateStore } from '../api'
import { OwnerOnlyNote } from '../components/SettingsLayout'

function Section({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-lg font-bold">{title}</h2>
      {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      <div className="tape-divider my-4" />
      {children}
    </Card>
  )
}

export default function StoreSettingsPage() {
  const query = useStore()
  if (!query.data) return <Spinner />
  return <StoreSettingsForm store={query.data} />
}

function StoreSettingsForm({ store }: { store: Store }) {
  const me = useCurrentUser()
  const canEdit = me.permissions.can_edit_store
  const save = useUpdateStore()
  const [form, setForm] = useState<Store>(store)

  const set = <K extends keyof Store>(key: K, value: Store[K]) => setForm({ ...form, [key]: value })
  const dirty = JSON.stringify(form) !== JSON.stringify(store)

  const percentInput = (key: 'tax_rate' | 'cashier_max_discount_percent') => (raw: string) => {
    if (raw === '' || normalizeDecimalInput(raw, 2) !== null || /^\d+\.$/.test(raw)) set(key, raw)
  }

  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    const { id: _id, currency: _currency, ...data } = form
    save.mutate(data, {
      onSuccess: () => toast('Settings saved.'),
      onError: (err) => toast(errorMessage(err), 'error'),
    })
  }

  const err = (field: string) => fieldError(save.error, field)

  return (
    <form onSubmit={onSubmit} className="space-y-5 pb-20">
      {!canEdit && <OwnerOnlyNote />}
      <fieldset disabled={!canEdit} className="space-y-5">
        <Section title="Shop details" description="Shown on bills and receipts.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Shop name"
              value={form.name}
              onChange={(e) => set('name', e.target.value)}
              error={err('name')}
            />
            <Input
              label="Phone"
              inputMode="tel"
              value={form.phone}
              onChange={(e) => set('phone', e.target.value)}
            />
            <Textarea
              label="Address"
              className="sm:col-span-2"
              rows={2}
              value={form.address}
              onChange={(e) => set('address', e.target.value)}
            />
            <Input label="NTN (optional)" value={form.ntn} onChange={(e) => set('ntn', e.target.value)} />
          </div>
        </Section>

        <Section title="Sales rules" description="How cashiers and managers may sell.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Cashier discount limit"
              suffix="%"
              inputMode="decimal"
              value={form.cashier_max_discount_percent}
              onChange={(e) => percentInput('cashier_max_discount_percent')(e.target.value)}
              error={err('cashier_max_discount_percent')}
              hint="A bigger discount needs a manager or the owner."
            />
            <Input
              label="Returns allowed for"
              suffix="days"
              inputMode="numeric"
              value={String(form.return_days_limit)}
              onChange={(e) =>
                /^\d{0,3}$/.test(e.target.value) && set('return_days_limit', Number(e.target.value))
              }
              error={err('return_days_limit')}
              hint="After this, only a manager or the owner can accept a return."
            />
          </div>
          <div className="mt-2 divide-y divide-line">
            <Switch
              label="Cashiers can give udhaar"
              description="Cashiers may make bills on credit for known customers."
              checked={form.cashiers_can_give_credit}
              onCheckedChange={(v) => set('cashiers_can_give_credit', v)}
              disabled={!canEdit}
            />
            <Switch
              label="Managers can see cost price"
              description="Cashiers never see cost. The owner always does."
              checked={form.managers_can_see_cost}
              onCheckedChange={(v) => set('managers_can_see_cost', v)}
              disabled={!canEdit}
            />
            <Switch
              label="Extra discount on sale items"
              description="Allow a manual discount on items that already have a promotion."
              checked={form.allow_manual_discount_on_promo}
              onCheckedChange={(v) => set('allow_manual_discount_on_promo', v)}
              disabled={!canEdit}
            />
            <Switch
              label="Sell when stock is zero"
              description="Allow bills even if the system shows no stock (negative stock)."
              checked={form.allow_negative_stock}
              onCheckedChange={(v) => set('allow_negative_stock', v)}
              disabled={!canEdit}
            />
          </div>
        </Section>

        <Section title="Tax" description="Leave 0 if you do not charge sales tax.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Sales tax"
              suffix="%"
              inputMode="decimal"
              value={form.tax_rate}
              onChange={(e) => percentInput('tax_rate')(e.target.value)}
              error={err('tax_rate')}
            />
          </div>
          <Switch
            label="Prices already include tax"
            description="On: the tag price is what the customer pays."
            checked={form.prices_include_tax}
            onCheckedChange={(v) => set('prices_include_tax', v)}
            disabled={!canEdit}
          />
        </Section>

        <Section title="Printing" description="Bills and barcode labels.">
          <div className="grid gap-4 sm:grid-cols-2">
            <Textarea
              label="Bill header"
              rows={2}
              placeholder="e.g. Faran Clothing — Main Bazar, Khanpur"
              value={form.receipt_header}
              onChange={(e) => set('receipt_header', e.target.value)}
            />
            <Textarea
              label="Bill footer"
              rows={2}
              placeholder="e.g. Exchange within 14 days with bill. No cash refund on sale items."
              value={form.receipt_footer}
              onChange={(e) => set('receipt_footer', e.target.value)}
            />
            <Select
              label="Label printing"
              value={form.label_mode}
              onChange={(e) => set('label_mode', e.target.value as Store['label_mode'])}
              options={[
                { value: 'a4_sheet', label: 'A4 sheet (many labels per page)' },
                { value: 'label_printer', label: 'Label printer (one by one)' },
              ]}
            />
          </div>
          <Switch
            label="Show SKU on labels"
            checked={form.label_show_sku}
            onCheckedChange={(v) => set('label_show_sku', v)}
            disabled={!canEdit}
          />
        </Section>
      </fieldset>

      {canEdit && (
        <div className="sticky bottom-20 z-10 flex justify-end md:bottom-4">
          <Button
            type="submit"
            size="lg"
            loading={save.isPending}
            disabled={!dirty}
            className="shadow-(--shadow-lift)"
          >
            {!save.isPending && <Save className="size-5" aria-hidden />}
            {dirty ? 'Save changes' : 'Saved'}
          </Button>
        </div>
      )}
    </form>
  )
}
