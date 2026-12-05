import { shouldLoad3D, type DeviceInfo } from './effects'

const desktop: DeviceInfo = {
  screenWidth: 1440,
  reducedMotion: false,
  cores: 8,
  memoryGb: 8,
  reduceEffects: false,
  webgl: true,
}

describe('shouldLoad3D', () => {
  it('loads on a strong desktop', () => {
    expect(shouldLoad3D(desktop)).toBe(true)
  })

  it('skips phones and small screens', () => {
    expect(shouldLoad3D({ ...desktop, screenWidth: 767 })).toBe(false)
    expect(shouldLoad3D({ ...desktop, screenWidth: 390 })).toBe(false)
    expect(shouldLoad3D({ ...desktop, screenWidth: 768 })).toBe(true)
  })

  it('skips 4 or fewer CPU cores', () => {
    expect(shouldLoad3D({ ...desktop, cores: 4 })).toBe(false)
    expect(shouldLoad3D({ ...desktop, cores: 2 })).toBe(false)
  })

  it('skips 4 GB memory or less', () => {
    expect(shouldLoad3D({ ...desktop, memoryGb: 4 })).toBe(false)
    expect(shouldLoad3D({ ...desktop, memoryGb: 2 })).toBe(false)
  })

  it('does not punish browsers that hide cores or memory', () => {
    expect(shouldLoad3D({ ...desktop, cores: undefined, memoryGb: undefined })).toBe(true)
  })

  it('respects reduced motion, the Reduce effects setting and missing WebGL', () => {
    expect(shouldLoad3D({ ...desktop, reducedMotion: true })).toBe(false)
    expect(shouldLoad3D({ ...desktop, reduceEffects: true })).toBe(false)
    expect(shouldLoad3D({ ...desktop, webgl: false })).toBe(false)
  })
})
