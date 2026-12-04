/**
 * Login 3D scene: a fabric roll slowly turning while its cloth unrolls and waves.
 *
 * Loaded lazily (own chunk) and only on the login screen. Built from code, so it needs no model
 * download; it can later be swapped for a compressed GLB made in Blender (docs/UI_DESIGN.md §3).
 */

import { ContactShadows, Float } from '@react-three/drei'
import { Canvas, useFrame } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'

const INK = '#1f2340'
const THREAD = '#c8963e'
const LINEN = '#f6f1e9'

/** Woven fabric texture drawn on a canvas: linen base, ink check, gold thread lines. */
function useFabricTexture() {
  return useMemo(() => {
    const size = 256
    const canvas = document.createElement('canvas')
    canvas.width = size
    canvas.height = size
    const ctx = canvas.getContext('2d')
    if (ctx) {
      ctx.fillStyle = '#2c3157'
      ctx.fillRect(0, 0, size, size)
      // fine weave
      ctx.globalAlpha = 0.18
      ctx.fillStyle = LINEN
      for (let i = 0; i < size; i += 4) {
        ctx.fillRect(i, 0, 1, size)
        ctx.fillRect(0, i, size, 1)
      }
      // check pattern
      ctx.globalAlpha = 0.35
      ctx.fillStyle = INK
      for (let i = 0; i < size; i += 64) {
        ctx.fillRect(i, 0, 24, size)
        ctx.fillRect(0, i, size, 24)
      }
      // gold threads
      ctx.globalAlpha = 0.9
      ctx.fillStyle = THREAD
      for (let i = 30; i < size; i += 64) {
        ctx.fillRect(i, 0, 2, size)
        ctx.fillRect(0, i, size, 2)
      }
    }
    const texture = new THREE.CanvasTexture(canvas)
    texture.wrapS = THREE.RepeatWrapping
    texture.wrapT = THREE.RepeatWrapping
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = 4
    return texture
  }, [])
}

function Roll({ texture }: { texture: THREE.Texture }) {
  const group = useRef<THREE.Group>(null)
  const sheet = useRef<THREE.Mesh>(null)

  const rollTexture = useMemo(() => {
    const t = texture.clone()
    t.repeat.set(6, 2)
    t.needsUpdate = true
    return t
  }, [texture])

  const sheetTexture = useMemo(() => {
    const t = texture.clone()
    t.repeat.set(2, 3)
    t.needsUpdate = true
    return t
  }, [texture])

  // Cloth hanging from the roll: a plane we bend with waves every frame.
  const sheetGeometry = useMemo(() => {
    const geometry = new THREE.PlaneGeometry(2.3, 2.6, 24, 36)
    geometry.translate(0, -1.3, 0) // top edge at y = 0 (attached to the roll)
    return geometry
  }, [])
  const basePositions = useMemo(
    () => Float32Array.from(sheetGeometry.attributes.position.array as Float32Array),
    [sheetGeometry],
  )

  useFrame((state, delta) => {
    if (group.current) group.current.rotation.y += delta * 0.18
    const mesh = sheet.current
    if (!mesh) return
    const t = state.clock.elapsedTime
    const positions = mesh.geometry.attributes.position as THREE.BufferAttribute
    for (let i = 0; i < positions.count; i++) {
      const x = basePositions[i * 3]
      const y = basePositions[i * 3 + 1]
      const depth = -y // 0 at the roll, grows downwards
      const wave = Math.sin(depth * 2.1 - t * 1.6 + x * 0.9) * 0.12 * depth * 0.6
      const curl = depth * depth * 0.07 // cloth falls slightly forward
      positions.setZ(i, wave + curl)
    }
    positions.needsUpdate = true
    mesh.geometry.computeVertexNormals()
  })

  return (
    <group ref={group}>
      {/* roll body (cylinder lies on its side) */}
      <mesh rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.62, 0.62, 2.6, 64, 1, true]} />
        <meshStandardMaterial map={rollTexture} roughness={0.85} side={THREE.DoubleSide} />
      </mesh>
      {/* roll ends: fabric layers + cardboard core */}
      {[-1.3, 1.3].map((x) => (
        <group key={x} position={[x, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <mesh rotation={[x > 0 ? 0 : Math.PI, 0, 0]}>
            <ringGeometry args={[0.16, 0.62, 48]} />
            <meshStandardMaterial color="#3b416d" roughness={0.9} side={THREE.DoubleSide} />
          </mesh>
          <mesh>
            <cylinderGeometry args={[0.16, 0.16, 0.08, 32]} />
            <meshStandardMaterial color={THREAD} metalness={0.3} roughness={0.4} />
          </mesh>
        </group>
      ))}
      {/* unrolled cloth */}
      <mesh ref={sheet} geometry={sheetGeometry} position={[0, -0.55, 0.3]} castShadow>
        <meshStandardMaterial map={sheetTexture} roughness={0.9} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

/** Small thread spools floating around the roll. */
function Spool({ position, color }: { position: [number, number, number]; color: string }) {
  return (
    <Float speed={1.6} rotationIntensity={1.2} floatIntensity={1.4}>
      <group position={position} rotation={[0.4, 0.3, 0.2]}>
        <mesh castShadow>
          <cylinderGeometry args={[0.16, 0.16, 0.34, 32]} />
          <meshStandardMaterial color={color} roughness={0.6} />
        </mesh>
        {[-0.19, 0.19].map((y) => (
          <mesh key={y} position={[0, y, 0]}>
            <cylinderGeometry args={[0.21, 0.21, 0.04, 32]} />
            <meshStandardMaterial color={LINEN} roughness={0.5} />
          </mesh>
        ))}
      </group>
    </Float>
  )
}

export default function FabricRollScene() {
  const texture = useFabricTexture()
  return (
    <Canvas
      shadows={{ type: THREE.PCFShadowMap }}
      dpr={[1, 1.5]}
      camera={{ position: [0, 0.2, 7], fov: 40 }}
      gl={{ antialias: true, powerPreference: 'low-power', alpha: true }}
      aria-hidden
    >
      <ambientLight intensity={0.55} />
      <directionalLight position={[3, 5, 4]} intensity={1.4} castShadow shadow-mapSize={[1024, 1024]} />
      <pointLight position={[-3, 1, 2]} intensity={14} color={THREAD} />

      <Float speed={1.1} rotationIntensity={0.25} floatIntensity={0.6}>
        <group position={[0, 1.2, 0]} rotation={[0.15, 0, -0.08]}>
          <Roll texture={texture} />
        </group>
      </Float>

      <Spool position={[-2.1, 1.3, -0.6]} color={THREAD} />
      <Spool position={[1.9, -0.4, 0.2]} color="#8e2a3b" />
      <Spool position={[1.5, 2, -1]} color={LINEN} />

      <ContactShadows position={[0, -2.4, 0]} opacity={0.35} scale={8} blur={2.6} far={4} color={INK} />
    </Canvas>
  )
}
