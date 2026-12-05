import { Component, lazy, Suspense, useEffect, useState, type ReactNode } from 'react'
import { canShow3D, whenIdle } from '@/lib/effects'

// Separate chunk: three.js is never downloaded by work screens.
const FabricRollScene = lazy(() => import('./FabricRollScene'))

/** Static picture used when 3D is off, still loading, or fails. */
export function StaticFabricArt() {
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

class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed ? <StaticFabricArt /> : this.props.children
  }
}

/** 3D fabric roll on strong desktops (loaded when idle), otherwise the static picture. */
export function LoginHero() {
  const [allowed] = useState(canShow3D)
  // Start loading three.js only when the browser is idle, so the login form is ready first.
  const [ready, setReady] = useState(false)
  useEffect(() => (allowed ? whenIdle(() => setReady(true)) : undefined), [allowed])
  if (!allowed || !ready) return <StaticFabricArt />
  return (
    <SceneBoundary>
      <Suspense fallback={<StaticFabricArt />}>
        <FabricRollScene />
      </Suspense>
    </SceneBoundary>
  )
}
