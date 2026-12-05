/**
 * "Reduce effects" — decides whether 3D and heavy animation may run.
 * 3D is skipped when the user turned on Reduce effects, the OS asks for reduced motion,
 * WebGL is missing, the screen is small (phones), or the device looks weak.
 */

const KEY = 'sp.reduceEffects'

export function getReduceEffectsSetting(): boolean {
  try {
    return window.localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

export function setReduceEffectsSetting(on: boolean) {
  try {
    window.localStorage.setItem(KEY, on ? '1' : '0')
  } catch {
    /* ignore */
  }
}

export function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

export function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return Boolean(canvas.getContext('webgl2') ?? canvas.getContext('webgl'))
  } catch {
    return false
  }
}

/** What the 3D check looks at. Kept as plain data so it is easy to test. */
export type DeviceInfo = {
  screenWidth: number
  reducedMotion: boolean
  cores?: number
  memoryGb?: number
  reduceEffects: boolean
  webgl: boolean
}

/**
 * The login 3D scene (three.js, ~850 KB) blocks a phone's main thread for most of a second, so it
 * only loads on a wide screen with more than 4 CPU cores and more than 4 GB memory (when the browser
 * tells us; Safari and Firefox do not report memory). Everyone else sees the light static picture.
 */
export function shouldLoad3D(info: DeviceInfo): boolean {
  if (info.reduceEffects || info.reducedMotion || !info.webgl) return false
  if (info.screenWidth < 768) return false
  if (info.cores !== undefined && info.cores <= 4) return false
  if (info.memoryGb !== undefined && info.memoryGb <= 4) return false
  return true
}

export function currentDeviceInfo(): DeviceInfo {
  const nav = navigator as Navigator & { deviceMemory?: number }
  return {
    screenWidth: window.innerWidth,
    reducedMotion: prefersReducedMotion(),
    cores: nav.hardwareConcurrency || undefined,
    memoryGb: nav.deviceMemory,
    reduceEffects: getReduceEffectsSetting(),
    webgl: false, // filled in below only when the cheaper checks pass
  }
}

export function canShow3D(): boolean {
  const info = currentDeviceInfo()
  // WebGL is checked last: making a test canvas costs a little, so skip it when 3D is off anyway.
  if (!shouldLoad3D({ ...info, webgl: true })) return false
  return hasWebGL()
}

/** Run work when the browser is idle (after the login form is on screen). */
export function whenIdle(work: () => void): () => void {
  const w = window as Window & {
    requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number
    cancelIdleCallback?: (id: number) => void
  }
  if (typeof w.requestIdleCallback === 'function') {
    const id = w.requestIdleCallback(work, { timeout: 3000 })
    return () => w.cancelIdleCallback?.(id)
  }
  const id = window.setTimeout(work, 1500)
  return () => window.clearTimeout(id)
}
