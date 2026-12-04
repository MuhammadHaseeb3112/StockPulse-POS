/**
 * "Reduce effects" — decides whether 3D and heavy animation may run.
 * 3D is skipped when the user turned on Reduce effects, the OS asks for reduced motion,
 * WebGL is missing, or the device looks weak.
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

export function isWeakDevice(): boolean {
  const nav = navigator as Navigator & { deviceMemory?: number }
  const lowCores = (nav.hardwareConcurrency ?? 4) <= 2
  const lowMemory = (nav.deviceMemory ?? 4) <= 2
  return lowCores || lowMemory
}

export function canShow3D(): boolean {
  return !getReduceEffectsSetting() && !prefersReducedMotion() && !isWeakDevice() && hasWebGL()
}
