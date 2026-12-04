import { NeedleIcon } from '@/components/icons/ClothingIcons'
import { EmptyState } from '@/components/ui'

/** Temporary page for modules that are built in later roadmap phases. */
export default function ComingSoonPage({ title, phase }: { title: string; phase: string }) {
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{title}</h1>
      <div className="tape-divider" />
      <EmptyState
        icon={<NeedleIcon size={34} />}
        title="Being stitched"
        description={`This screen is built in Phase ${phase} of the roadmap.`}
      />
    </div>
  )
}
