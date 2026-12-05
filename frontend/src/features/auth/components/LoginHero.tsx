/**
 * Login picture: a light SVG fabric roll. No 3D and no extra download, so the login page
 * opens fast on every phone and PC.
 */
export function LoginHero() {
  return (
    <svg viewBox="0 0 320 300" className="h-full max-h-[320px] w-full" role="img" aria-label="Fabric roll">
      <defs>
        <pattern id="weave" width="16" height="16" patternUnits="userSpaceOnUse">
          <rect width="16" height="16" fill="#2c3157" />
          <rect width="6" height="16" fill="#1f2340" opacity="0.5" />
          <rect width="16" height="6" fill="#1f2340" opacity="0.5" />
          <rect x="11" width="1.2" height="16" fill="#c8963e" />
          <rect y="11" width="16" height="1.2" fill="#c8963e" />
        </pattern>
      </defs>
      <path d="M70 120 h180 v120 c0 20-40 30-90 30s-90-10-90-30z" fill="url(#weave)" />
      <rect x="40" y="70" width="240" height="70" rx="35" fill="url(#weave)" />
      <ellipse cx="40" cy="105" rx="14" ry="35" fill="#3b416d" />
      <ellipse cx="40" cy="105" rx="5" ry="12" fill="#c8963e" />
      <path d="M60 290 h200" stroke="#c8963e" strokeWidth="3" strokeDasharray="6 6" strokeLinecap="round" />
    </svg>
  )
}
