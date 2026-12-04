import { useMemo } from 'react'
import { barRects, canEncode, code128Pattern } from '../barcode'

const QUIET = 10 // blank modules on each side so scanners find the start

/**
 * Code 128 barcode as crisp SVG bars with a fixed bar width in mm (`moduleMm`), so every
 * bar lands on whole printer dots (0.25 mm = 2 dots on a 203 dpi label printer).
 * Long codes shrink to `maxWidthMm`.
 */
export function Barcode({
  value,
  moduleMm,
  maxWidthMm,
  className,
}: {
  value: string
  moduleMm: number
  maxWidthMm: number
  className?: string
}) {
  const bars = useMemo(() => (canEncode(value) ? barRects(code128Pattern(value)) : null), [value])
  if (!bars) return <p className="text-[6pt]">Code cannot be printed</p>
  const last = bars[bars.length - 1]
  const modules = last[0] + last[1] + QUIET * 2
  const widthMm = Math.min(modules * moduleMm, maxWidthMm)
  return (
    <svg
      viewBox={`0 0 ${modules} 40`}
      preserveAspectRatio="none"
      shapeRendering="crispEdges"
      className={className}
      style={{ width: `${widthMm}mm` }}
      role="img"
      aria-label={`Barcode ${value}`}
    >
      <rect width={modules} height={40} fill="#fff" />
      {bars.map(([x, w]) => (
        <rect key={x} x={x + QUIET} width={w} height={40} fill="#000" />
      ))}
    </svg>
  )
}
