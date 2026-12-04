import type { SVGProps } from 'react'

/** Custom clothing icons in the Lucide style (24×24, stroke = currentColor). */

type IconProps = SVGProps<SVGSVGElement> & { size?: number }

function Base({ size = 24, children, ...props }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      {...props}
    >
      {children}
    </svg>
  )
}

export function HangerIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M12 7.5a2 2 0 1 0-2-2" />
      <path d="M12 7.5v1.2L3.4 15.3A1.2 1.2 0 0 0 4.1 17.5h15.8a1.2 1.2 0 0 0 .7-2.2L12 8.7" />
    </Base>
  )
}

export function FabricRollIcon(props: IconProps) {
  return (
    <Base {...props}>
      <ellipse cx="6" cy="12" rx="3" ry="7" />
      <path d="M6 5h11c1.7 0 3 3.1 3 7s-1.3 7-3 7H6" />
      <path d="M6 12h.01" />
      <path d="M11 5v14" strokeDasharray="1.5 2" />
    </Base>
  )
}

export function MeasuringTapeIcon(props: IconProps) {
  return (
    <Base {...props}>
      <circle cx="9" cy="11" r="6" />
      <circle cx="9" cy="11" r="2" />
      <path d="M15 11v6h6" />
      <path d="M17 17v-1.5M19 17v-1.5" />
    </Base>
  )
}

export function NeedleIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="m4 20 13.5-13.5" />
      <path d="M17.5 6.5 19 5a1.4 1.4 0 0 0-2-2l-1.5 1.5a1.4 1.4 0 0 0 2 2z" />
      <path d="M4 20c2-4 8-3 9-7s4-4 6-2" strokeDasharray="1.5 2" />
    </Base>
  )
}

export function ShirtFoldIcon(props: IconProps) {
  return (
    <Base {...props}>
      <path d="M8 4h8l4 3-2.5 3L16 9v11H8V9l-1.5 1L4 7z" />
      <path d="M10 4a2 2 0 0 0 4 0" />
    </Base>
  )
}
