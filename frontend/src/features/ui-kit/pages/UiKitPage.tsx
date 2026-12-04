import { Banknote, Package, Receipt, Users } from 'lucide-react'
import { useState } from 'react'
import {
  FabricRollIcon,
  HangerIcon,
  MeasuringTapeIcon,
  NeedleIcon,
  ShirtFoldIcon,
} from '@/components/icons/ClothingIcons'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  MoneyInput,
  QtyInput,
  Spinner,
  StatCard,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui'
import { formatMoney, formatQty } from '@/lib/money'

const SWATCHES = [
  ['ink', 'bg-ink'],
  ['thread', 'bg-thread'],
  ['linen', 'bg-linen'],
  ['chalk', 'bg-chalk'],
  ['maroon', 'bg-maroon'],
  ['fern', 'bg-fern'],
  ['slate', 'bg-slate'],
] as const

/** Development-only page that shows every base component (route /ui-kit). Sample values only. */
export default function UiKitPage() {
  const [price, setPrice] = useState('1500')
  const [meters, setMeters] = useState('2.5')
  const [pieces, setPieces] = useState('3')
  const [open, setOpen] = useState(false)

  return (
    <div className="mx-auto max-w-6xl space-y-10">
      <header>
        <p className="text-sm font-semibold text-accent-text">Design system</p>
        <h1 className="text-3xl font-extrabold tracking-tight">UI kit</h1>
        <p className="mt-1 text-muted">Sample data only. This page is hidden in production builds.</p>
      </header>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Colors</h2>
        <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {SWATCHES.map(([name, cls]) => (
            <div key={name} className="overflow-hidden rounded-2xl border border-line bg-surface">
              <div className={`h-16 ${cls}`} />
              <p className="px-3 py-2 text-sm font-semibold">{name}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Buttons and badges</h2>
        <div className="flex flex-wrap items-center gap-3">
          <Button>Primary</Button>
          <Button variant="accent">Accent</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="success">Pay</Button>
          <Button variant="danger">Void</Button>
          <Button loading>Saving</Button>
          <Button size="lg">Large</Button>
          <Spinner />
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge tone="paid">Paid</Badge>
          <Badge tone="partial">Partial</Badge>
          <Badge tone="unpaid">Unpaid</Badge>
          <Badge tone="voided">Voided</Badge>
          <Badge tone="promo">Promo</Badge>
          <Badge>Neutral</Badge>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Inputs</h2>
        <Card className="grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
          <Input label="Product name" placeholder="Lawn 3-piece" />
          <MoneyInput
            label="Sale price"
            value={price}
            onValueChange={setPrice}
            hint={formatMoney(price || '0')}
          />
          <QtyInput
            label="Fabric"
            unit="m"
            value={meters}
            onValueChange={setMeters}
            hint={formatQty(meters, 'm')}
          />
          <QtyInput
            label="Pieces"
            unit="pc"
            allowDecimal={false}
            value={pieces}
            onValueChange={setPieces}
            error={pieces === '' ? 'Enter a quantity' : undefined}
          />
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Stat cards</h2>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard label="Today sales" value={formatMoney('45200')} icon={<Receipt className="size-5" />} />
          <StatCard label="Bills" value="38" icon={<Package className="size-5" />} />
          <StatCard
            label="Udhaar recovered"
            value={formatMoney('12000')}
            tone="good"
            icon={<Banknote className="size-5" />}
          />
          <StatCard
            label="Overdue udhaar"
            value={formatMoney('8750')}
            tone="bad"
            hint="4 customers"
            icon={<Users className="size-5" />}
          />
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Tabs and table</h2>
        <Tabs defaultValue="qty">
          <TabsList>
            <TabsTrigger value="qty">Quantity</TabsTrigger>
            <TabsTrigger value="price">Price</TabsTrigger>
            <TabsTrigger value="cost">Cost</TabsTrigger>
          </TabsList>
          <TabsContent value="qty">
            <Table>
              <THead>
                <tr>
                  <TH>Size</TH>
                  <TH numeric>Black</TH>
                  <TH numeric>Maroon</TH>
                </tr>
              </THead>
              <TBody>
                {['S', 'M', 'L'].map((size, i) => (
                  <TR key={size}>
                    <TD className="font-semibold">{size}</TD>
                    <TD numeric>{formatQty(String(4 + i))}</TD>
                    <TD numeric>{formatQty(String(2 + i))}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </TabsContent>
          <TabsContent value="price">
            <p className="text-muted">Price grid (Phase 1A).</p>
          </TabsContent>
          <TabsContent value="cost">
            <p className="text-muted">Cost grid, owner only (Phase 1A).</p>
          </TabsContent>
        </Tabs>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Icons, empty state, modal</h2>
        <div className="flex flex-wrap gap-4 text-accent-text">
          <HangerIcon size={32} />
          <FabricRollIcon size={32} />
          <MeasuringTapeIcon size={32} />
          <NeedleIcon size={32} />
          <ShirtFoldIcon size={32} />
        </div>
        <EmptyState
          title="No products yet"
          description="Add your first article to start billing."
          action={<Button onClick={() => setOpen(true)}>Open modal</Button>}
        />
        <Modal
          open={open}
          onOpenChange={setOpen}
          title="Return Rs 300 cash to customer?"
          description="Bill Rs 3,700.00 — received Rs 4,000.00 by JazzCash."
          footer={
            <>
              <Button variant="secondary" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button variant="success" onClick={() => setOpen(false)}>
                Yes, change given
              </Button>
            </>
          }
        >
          <p className="num text-4xl font-extrabold text-fern">{formatMoney('300')}</p>
        </Modal>
      </section>
    </div>
  )
}
