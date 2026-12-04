'use client'

import { useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import * as THREE from 'three'

export default function LandingPage() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const cursorDotRef = useRef<HTMLDivElement>(null)
  const cursorRingRef = useRef<HTMLDivElement>(null)
  const cursorProgressRef = useRef<SVGCircleElement>(null)
  const [fading, setFading] = useState(false)
  const router = useRouter()

  useEffect(() => {
    if (!canvasRef.current) return

    const renderer = new THREE.WebGLRenderer({
      canvas: canvasRef.current,
      antialias: true,
      alpha: true,
    })
    renderer.setSize(window.innerWidth, window.innerHeight)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.setClearColor(0x000000, 1)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(
      60,
      window.innerWidth / window.innerHeight,
      0.1,
      1000
    )
    camera.position.set(0, 8, 28)
    camera.lookAt(0, 2, 0)

    const starGeo = new THREE.BufferGeometry()
    const starCount = 3000
    const starPositions = new Float32Array(starCount * 3)
    for (let i = 0; i < starCount; i++) {
      starPositions[i * 3] = (Math.random() - 0.5) * 300
      starPositions[i * 3 + 1] = Math.random() * 80 + 5
      starPositions[i * 3 + 2] = (Math.random() - 0.5) * 300
    }
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPositions, 3))
    const starMat = new THREE.PointsMaterial({
      color: 0xaaccdd,
      size: 0.15,
      transparent: true,
      opacity: 0.7,
    })
    const stars = new THREE.Points(starGeo, starMat)
    scene.add(stars)

    const W = 120, H = 120
    const terrainGeo = new THREE.PlaneGeometry(60, 60, W, H)
    terrainGeo.rotateX(-Math.PI / 2)

    const posAttr = terrainGeo.attributes.position
    const originalY = new Float32Array(posAttr.count)
    const terrainLift = new Float32Array(posAttr.count)

    function noise2D(x: number, y: number) {
      return (
        Math.sin(x * 1.3 + y * 0.9) * 0.5 +
        Math.sin(x * 2.1 - y * 1.7) * 0.3 +
        Math.sin(x * 0.5 + y * 2.3) * 0.4 +
        Math.sin(x * 3.7 + y * 1.1) * 0.15 +
        Math.sin(x * 0.77 + y * 1.96) * 0.2
      )
    }

    for (let i = 0; i < posAttr.count; i++) {
      const x = posAttr.getX(i)
      const z = posAttr.getZ(i)
      const dist = Math.sqrt(x * x + (z + 5) * (z + 5))
      const mountain = Math.max(0, 12 - dist * 0.7) * Math.exp(-dist * 0.04)
      const dx2 = x - 8, dz2 = z + 2
      const dist2 = Math.sqrt(dx2 * dx2 + dz2 * dz2)
      const peak2 = Math.max(0, 9 - dist2 * 0.65) * Math.exp(-dist2 * 0.05)
      const dx3 = x + 12, dz3 = z + 8
      const dist3 = Math.sqrt(dx3 * dx3 + dz3 * dz3)
      const peak3 = Math.max(0, 6 - dist3 * 0.6) * Math.exp(-dist3 * 0.06)
      const noiseVal = noise2D(x * 0.4, z * 0.4) * 1.5
      const y = mountain + peak2 + peak3 + noiseVal
      posAttr.setY(i, y)
      originalY[i] = y
    }
    terrainGeo.computeVertexNormals()

    const terrainMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      wireframe: true,
      transparent: true,
      opacity: 0.18,
    })
    const terrain = new THREE.Mesh(terrainGeo, terrainMat)
    terrain.position.set(0, -4, -5)
    scene.add(terrain)

    const terrainMat2 = new THREE.MeshBasicMaterial({
      color: 0x88ccee,
      wireframe: true,
      transparent: true,
      opacity: 0.06,
    })
    const terrain2 = terrain.clone()
    terrain2.material = terrainMat2
    terrain2.position.set(0, -3.8, -5)
    scene.add(terrain2)

    const sphereGeo = new THREE.IcosahedronGeometry(2.5, 4)
    const sPos = sphereGeo.attributes.position
    for (let i = 0; i < sPos.count; i++) {
      const x = sPos.getX(i), y = sPos.getY(i), z = sPos.getZ(i)
      const n = noise2D(x * 1.5, y * 1.5 + z) * 0.4
      const len = Math.sqrt(x * x + y * y + z * z)
      sPos.setXYZ(i, x + (x / len) * n, y + (y / len) * n, z + (z / len) * n)
    }
    sphereGeo.computeVertexNormals()

    const sphereMat = new THREE.MeshStandardMaterial({
      color: 0x333344,
      metalness: 0.9,
      roughness: 0.3,
      emissive: new THREE.Color(0x111122),
    })
    const sphere = new THREE.Mesh(sphereGeo, sphereMat)
    sphere.position.set(6, 6, -8)
    scene.add(sphere)

    const glowGeo = new THREE.SphereGeometry(3.2, 32, 32)
    const glowMat = new THREE.MeshBasicMaterial({
      color: 0x4488aa,
      transparent: true,
      opacity: 0.04,
      side: THREE.BackSide,
    })
    sphere.add(new THREE.Mesh(glowGeo, glowMat))

    scene.add(new THREE.AmbientLight(0x112233, 2))
    const pointLight = new THREE.PointLight(0x4499cc, 3, 30)
    pointLight.position.set(6, 10, 0)
    scene.add(pointLight)
    const rimLight = new THREE.DirectionalLight(0x6699bb, 1)
    rimLight.position.set(-10, 5, 10)
    scene.add(rimLight)

    function createSnowflakeTexture() {
      const size = 64
      const c = document.createElement('canvas')
      c.width = c.height = size
      const ctx = c.getContext('2d')!
      const cx = size / 2, cy = size / 2, r = size / 2 - 2
      ctx.clearRect(0, 0, size, size)
      const arms = 6
      ctx.strokeStyle = 'rgba(200,235,255,1)'
      ctx.lineWidth = 2
      ctx.lineCap = 'round'
      for (let i = 0; i < arms; i++) {
        const angle = (i / arms) * Math.PI * 2
        const ax = cx + Math.cos(angle) * r
        const ay = cy + Math.sin(angle) * r
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(ax, ay); ctx.stroke()
        for (let b = 0.3; b <= 0.7; b += 0.2) {
          const bx = cx + Math.cos(angle) * r * b
          const by = cy + Math.sin(angle) * r * b
          const brLen = r * 0.22
          const a1 = angle + Math.PI / 3
          const a2 = angle - Math.PI / 3
          ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(bx + Math.cos(a1) * brLen, by + Math.sin(a1) * brLen); ctx.stroke()
          ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(bx + Math.cos(a2) * brLen, by + Math.sin(a2) * brLen); ctx.stroke()
        }
      }
      ctx.beginPath(); ctx.arc(cx, cy, 2.5, 0, Math.PI * 2)
      ctx.fillStyle = 'rgba(220,245,255,1)'; ctx.fill()
      return new THREE.CanvasTexture(c)
    }

    const PARTICLE_COUNT = 300
    const pPositions = new Float32Array(PARTICLE_COUNT * 3)
    const pVelocities = new Float32Array(PARTICLE_COUNT * 3)
    const pLifetimes = new Float32Array(PARTICLE_COUNT)

    for (let i = 0; i < PARTICLE_COUNT; i++) {
      pPositions[i * 3] = (Math.random() - 0.5) * 60
      pPositions[i * 3 + 1] = Math.random() * 20 - 2
      pPositions[i * 3 + 2] = (Math.random() - 0.5) * 40 - 5
      pVelocities[i * 3] = (Math.random() - 0.5) * 0.005
      pVelocities[i * 3 + 1] = -Math.random() * 0.012 - 0.004
      pVelocities[i * 3 + 2] = (Math.random() - 0.5) * 0.005
      pLifetimes[i] = Math.random()
    }

    const pGeo = new THREE.BufferGeometry()
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPositions, 3))
    const pMat = new THREE.PointsMaterial({
      color: 0xffffff,
      size: 0.55,
      map: createSnowflakeTexture(),
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      sizeAttenuation: true,
    })
    const particles = new THREE.Points(pGeo, pMat)
    scene.add(particles)

    const mouseNDC = new THREE.Vector2(0, 0)
    const mouse3D = new THREE.Vector3(0, 0, 0)
    const mouseTerrain = new THREE.Vector3(0, 0, 0)
    let targetCamX = 0, targetCamY = 0
    let curDotX = 0, curDotY = 0, curRingX = 0, curRingY = 0

    const onMouseMove = (e: MouseEvent) => {
      curDotX = e.clientX; curDotY = e.clientY
      mouseNDC.x = (e.clientX / window.innerWidth) * 2 - 1
      mouseNDC.y = -(e.clientY / window.innerHeight) * 2 + 1
      targetCamX = (e.clientX / window.innerWidth - 0.5) * 4
      targetCamY = (e.clientY / window.innerHeight - 0.5) * 2
    }
    window.addEventListener('mousemove', onMouseMove)

    const raycaster = new THREE.Raycaster()
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -5)
    const terrainPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 4)

    function updateMouse3D() {
      raycaster.setFromCamera(mouseNDC, camera)
      raycaster.ray.intersectPlane(plane, mouse3D)
      raycaster.ray.intersectPlane(terrainPlane, mouseTerrain)
      mouseTerrain.x -= terrain.position.x
      mouseTerrain.z -= terrain.position.z
    }

    let camCX = 0, camCY = 0, t = 0
    let animId: number

    function animate() {
      animId = requestAnimationFrame(animate)
      t += 0.008

      if (cursorDotRef.current) {
        cursorDotRef.current.style.left = curDotX + 'px'
        cursorDotRef.current.style.top = curDotY + 'px'
      }
      if (cursorRingRef.current) {
        curRingX += (curDotX - curRingX) * 0.1
        curRingY += (curDotY - curRingY) * 0.1
        cursorRingRef.current.style.left = curRingX + 'px'
        cursorRingRef.current.style.top = curRingY + 'px'
      }

      camCX += (targetCamX - camCX) * 0.04
      camCY += (targetCamY - camCY) * 0.04
      camera.position.x = camCX
      camera.position.y = 8 - camCY * 0.5
      camera.lookAt(camCX * 0.3, 2, 0)

      sphere.position.y = 6 + Math.sin(t * 0.8) * 0.6
      sphere.rotation.y = t * 0.15
      sphere.rotation.x = t * 0.08

      stars.rotation.y = t * 0.003

      updateMouse3D()
      const posA = terrain.geometry.attributes.position
      const LIFT_RADIUS = 9
      const LIFT_HEIGHT = 2.5
      const LIFT_SPEED  = 0.05
      const FALL_SPEED  = 0.015

      for (let i = 0; i < posA.count; i++) {
        const vx = posA.getX(i), vz = posA.getZ(i)
        const ddx = vx - mouseTerrain.x
        const ddz = vz - mouseTerrain.z
        const d = Math.sqrt(ddx * ddx + ddz * ddz)
        const targetLift = d < LIFT_RADIUS
          ? LIFT_HEIGHT * Math.exp(-(d * d) / (LIFT_RADIUS * 0.7))
          : 0
        const speed = terrainLift[i] < targetLift ? LIFT_SPEED : FALL_SPEED
        terrainLift[i] += (targetLift - terrainLift[i]) * speed
        const wave = Math.sin(vx * 0.3 + t * 0.5) * 0.15 + Math.sin(vz * 0.4 + t * 0.4) * 0.1
        posA.setY(i, originalY[i] + wave + terrainLift[i])
      }
      posA.needsUpdate = true

      const pPos = particles.geometry.attributes.position
      for (let i = 0; i < PARTICLE_COUNT; i++) {
        const px = pPos.getX(i), py = pPos.getY(i), pz = pPos.getZ(i)
        const dx = mouse3D.x - px, dy = mouse3D.y - py, dz = mouse3D.z - pz
        const dist = Math.sqrt(dx * dx + dy * dy + dz * dz) + 0.001
        const force = Math.min(0.016, 0.6 / (dist * dist + 6))
        const attract = dist < 8 ? force * 1.5 : force * 0.1
        pVelocities[i * 3] += (dx / dist) * attract
        pVelocities[i * 3 + 1] += (dy / dist) * attract
        pVelocities[i * 3 + 2] += (dz / dist) * attract
        pVelocities[i * 3 + 1] -= 0.0008
        pVelocities[i * 3] += Math.sin(t * 0.15 + i * 0.5) * 0.0003
        pVelocities[i * 3] *= 0.985
        pVelocities[i * 3 + 1] *= 0.992
        pVelocities[i * 3 + 2] *= 0.985
        pPos.setX(i, px + pVelocities[i * 3])
        pPos.setY(i, py + pVelocities[i * 3 + 1])
        pPos.setZ(i, pz + pVelocities[i * 3 + 2])
        pLifetimes[i] -= 0.003
        if (pLifetimes[i] <= 0 || py < -6) {
          pPos.setX(i, (Math.random() - 0.5) * 60)
          pPos.setY(i, Math.random() * 8 + 14)
          pPos.setZ(i, (Math.random() - 0.5) * 40 - 5)
          pVelocities[i * 3] = (Math.random() - 0.5) * 0.008
          pVelocities[i * 3 + 1] = -Math.random() * 0.012 - 0.004
          pVelocities[i * 3 + 2] = (Math.random() - 0.5) * 0.008
          pLifetimes[i] = Math.random() * 0.8 + 0.2
        }
      }
      pPos.needsUpdate = true

      if (cursorProgressRef.current) {
        let nearCount = 0
        for (let i = 0; i < PARTICLE_COUNT; i++) {
          const px = pPos.getX(i), py2 = pPos.getY(i), pz = pPos.getZ(i)
          const dx = mouse3D.x - px, dy2 = mouse3D.y - py2, dz = mouse3D.z - pz
          const d = Math.sqrt(dx*dx + dy2*dy2 + dz*dz)
          if (d < 4) nearCount++
        }
        const CIRCUMFERENCE = 2 * Math.PI * 20
        const fill = Math.min(nearCount / 18, 1)
        const dash = fill * CIRCUMFERENCE
        cursorProgressRef.current.style.strokeDashoffset = String(CIRCUMFERENCE - dash)
        const glow = Math.round(fill * 12)
        cursorProgressRef.current.style.filter = `drop-shadow(0 0 ${glow}px rgba(120,200,240,0.9))`
      }
      renderer.render(scene, camera)
    }
    animate()

    const onResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight
      camera.updateProjectionMatrix()
      renderer.setSize(window.innerWidth, window.innerHeight)
    }
    window.addEventListener('resize', onResize)

    return () => {
      cancelAnimationFrame(animId)
      window.removeEventListener('mousemove', onMouseMove)
      window.removeEventListener('resize', onResize)
      renderer.dispose()
    }
  }, [])

  const handleClick = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('nav')) return
    setFading(true)
    setTimeout(() => router.push('/analytics'), 850)
  }

  return (
    <>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Share+Tech+Mono&family=Playfair+Display:ital@1&display=swap');

        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { background: #000; overflow: hidden; }

        @keyframes flicker {
          0%, 90%, 100% { opacity: 1; }
          92% { opacity: 0.3; }
          94% { opacity: 1; }
          96% { opacity: 0.5; }
          98% { opacity: 1; }
        }
        @keyframes pulse-dot {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.35; transform: scale(0.65); }
        }
        @keyframes fadeInUp {
          from { opacity: 0; transform: translateY(18px); }
          to   { opacity: 1; transform: translateY(0); }
        }

        /* NAV LINKS — Bebas Neue, büyük, geometric */
        .nav-link-item {
          font-family: 'Bebas Neue', 'Impact', sans-serif;
          font-size: 1.05rem;
          letter-spacing: 0.28em;
          color: rgba(255,255,255,0.82);
          text-transform: uppercase;
          text-decoration: none;
          cursor: none;
          font-weight: 400;
          transition: color 0.2s, text-shadow 0.2s;
        }
        .nav-link-item:hover {
          color: rgba(180,230,255,1);
          text-shadow: 0 0 16px rgba(120,200,240,0.9), 0 0 32px rgba(120,200,240,0.3);
        }

        /* LOGO — büyük Bebas Neue */
        .site-logo {
          font-family: 'Bebas Neue', 'Impact', sans-serif;
          font-size: 2.4rem;
          letter-spacing: 0.12em;
          color: rgba(255,255,255,0.95);
          line-height: 1;
          filter: drop-shadow(0 0 14px rgba(120,200,240,0.35));
        }

        /* COPYRIGHT — Share Tech Mono, çok ince */
        .copyright-text {
          font-family: 'Share Tech Mono', 'Courier New', monospace;
          font-size: 0.6rem;
          letter-spacing: 0.08em;
          color: rgba(180,210,230,0.5);
          line-height: 1.6;
        }

        /* STATUS BADGE */
        .status-badge {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          padding: 5px 12px;
          border: 1px solid rgba(120,200,240,0.25);
          border-radius: 2px;
          background: rgba(120,200,240,0.05);
        }
        .status-badge-label {
          font-family: 'Bebas Neue', sans-serif;
          font-size: 0.9rem;
          letter-spacing: 0.3em;
          color: rgba(200,235,255,0.9);
        }

        /* CENTER HERO TEXT */
        .hero-eyebrow {
          font-family: 'Share Tech Mono', monospace;
          font-size: 0.7rem;
          letter-spacing: 0.55em;
          color: rgba(100,180,220,0.6);
          text-transform: uppercase;
          animation: flicker 4s ease-in-out infinite, fadeInUp 1s ease 0.2s both;
        }

        .hero-title {
          font-family: 'Bebas Neue', 'Impact', sans-serif;
          font-size: clamp(3.5rem, 8vw, 7rem);
          letter-spacing: 0.18em;
          color: rgba(255,255,255,0.96);
          text-transform: uppercase;
          line-height: 0.95;
          filter: drop-shadow(0 0 30px rgba(120,200,240,0.2));
          animation: fadeInUp 1s ease 0.4s both;
        }

        .hero-subtitle {
          font-family: 'Playfair Display', 'Georgia', serif;
          font-style: italic;
          font-size: 0.85rem;
          letter-spacing: 0.12em;
          color: rgba(140,200,230,0.6);
          animation: fadeInUp 1s ease 0.6s both;
        }

        .hero-cta {
          font-family: 'Share Tech Mono', monospace;
          font-size: 0.6rem;
          letter-spacing: 0.38em;
          color: rgba(100,180,220,0.45);
          text-transform: uppercase;
          animation: flicker 4s ease-in-out 0.5s infinite, fadeInUp 1s ease 0.8s both;
        }

        /* BOTTOM WATERMARK */
        .bottom-watermark {
          font-family: 'Bebas Neue', sans-serif;
        }

        /* BOTTOM-LEFT CORNER INFO */
        .corner-info {
          font-family: 'Share Tech Mono', monospace;
          font-size: 0.58rem;
          letter-spacing: 0.18em;
          color: rgba(120,180,210,0.45);
          line-height: 1.8;
          text-transform: uppercase;
        }

        /* RIGHT SIDE MANIFESTO */
        .manifesto-label {
          font-family: 'Share Tech Mono', monospace;
          font-size: 0.6rem;
          letter-spacing: 0.3em;
          color: rgba(160,210,240,0.5);
          text-transform: uppercase;
        }
        .manifesto-text {
          font-family: 'Playfair Display', 'Georgia', serif;
          font-style: italic;
          font-size: 0.72rem;
          color: rgba(200,230,245,0.65);
          line-height: 1.7;
          text-align: right;
          max-width: 180px;
        }
      `}</style>

      <canvas
        ref={canvasRef}
        style={{ display: 'block', position: 'fixed', top: 0, left: 0 }}
      />

      {/* Fade overlay */}
      <div style={{
        position: 'fixed', inset: 0, zIndex: 9990,
        background: '#000',
        opacity: fading ? 1 : 0,
        pointerEvents: fading ? 'all' : 'none',
        transition: 'opacity 0.8s ease',
      }} />

      {/* Click layer */}
      <div
        onClick={handleClick}
        style={{ position: 'fixed', inset: 0, zIndex: 5, cursor: 'none' }}
      />

      {/* ── NAVBAR ── */}
      <nav style={{
        position: 'fixed', top: 0, left: 0, width: '100%', zIndex: 100,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 2.8rem', height: '68px',
        background: 'linear-gradient(180deg, rgba(2,8,18,0.88) 0%, rgba(2,8,18,0) 100%)',
        backdropFilter: 'blur(6px)',
        WebkitBackdropFilter: 'blur(6px)',
        borderBottom: '1px solid rgba(120,200,240,0.1)',
      }}>
        {/* Left: nav links */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '2.4rem' }}>
          <a href="/analytics" className="nav-link-item">İstasyon Seç</a>
          <div style={{ width: '1px', height: '16px', background: 'rgba(120,200,240,0.15)' }} />
          <a href="/analytics" className="nav-link-item">Analiz Yap</a>
        </div>

        {/* Center: SVG logo */}
        <div style={{ position: 'absolute', left: '50%', transform: 'translateX(-50%)' }}>
          <svg width="48" height="36" viewBox="0 0 80 60" fill="none"
            style={{ opacity: 0.95, filter: 'drop-shadow(0 0 10px rgba(120,200,240,0.5))' }}>
            <polyline points="52,48 68,18 84,48" stroke="rgba(120,200,240,0.35)" strokeWidth="1.5" strokeLinejoin="round" />
            <polyline points="4,48 28,8 44,32" stroke="rgba(220,240,255,0.95)" strokeWidth="2" strokeLinejoin="round" />
            <polyline points="44,32 58,14 76,48" stroke="rgba(220,240,255,0.95)" strokeWidth="2" strokeLinejoin="round" />
            <polyline points="24,14 28,8 32,14" stroke="rgba(255,255,255,1)" strokeWidth="1.8" strokeLinejoin="round" />
            <polyline points="54,20 58,14 62,20" stroke="rgba(255,255,255,1)" strokeWidth="1.8" strokeLinejoin="round" />
          </svg>
        </div>

        {/* Right: status badge */}
        <div className="status-badge">
          <div style={{
            width: '6px', height: '6px', borderRadius: '50%',
            background: 'rgba(100,220,255,1)',
            boxShadow: '0 0 8px rgba(100,220,255,0.8)',
            animation: 'pulse-dot 2.5s ease-in-out infinite',
          }} />
          <span className="status-badge-label">TÜBİTAK</span>
        </div>
      </nav>

      {/* ── HERO TEXT (center) ── */}
      <div style={{
        position: 'fixed', top: 0, left: 0, width: '100%', height: '100%',
        pointerEvents: 'none', zIndex: 10,
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        justifyContent: 'flex-start', paddingTop: '20vh',
        gap: '0.8rem',
      }}>
        <div className="hero-eyebrow">— ÇIĞ Gözlem Sistemi —</div>
        <div className="hero-title">CRYO</div>
        
      </div>

      {/* ── BOTTOM WATERMARK ── */}
      <div style={{ position: 'fixed', bottom: 0, left: 0, width: '100%', zIndex: 10, pointerEvents: 'none', overflow: 'hidden' }}>
        <svg viewBox="0 0 1400 280" xmlns="http://www.w3.org/2000/svg" style={{ width: '100%', height: 'auto', display: 'block' }}>
          <text x="50%" y="240" textAnchor="middle"
            fontFamily="'Bebas Neue', Impact, sans-serif" fontSize="220" fontWeight="400"
            letterSpacing="60" fill="none" stroke="rgba(140,175,195,0.12)" strokeWidth="1">
            METEO
          </text>
        </svg>
      </div>

      {/* ── BOTTOM-LEFT CORNER INFO ── */}
      <div style={{
        position: 'fixed', bottom: '2rem', left: '2.8rem',
        zIndex: 20, pointerEvents: 'none',
      }}>
        <div className="corner-info">
          // Copyright © 2026<br />
          Meteoroloji Gözlem<br />
          Tüm Hakları Saklıdır
        </div>
      </div>

      {/* ── RIGHT SIDE MANIFESTO ── */}
      <div style={{
        position: 'fixed', top: '5.5rem', right: '2.8rem',
        zIndex: 20, pointerEvents: 'none',
        display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '0.5rem',
      }}>
        <div className="manifesto-label">////// Hakkında</div>
        <div className="manifesto-text">
          Gerçek zamanlı atmosferik<br />
          gözlem verileriyle desteklenen,<br />
          bilimsel çığ analiz
          platformu.
        </div>
      </div>

      {/* ── CUSTOM CURSOR ── */}
      <div ref={cursorDotRef} style={{
        position: 'fixed', width: '6px', height: '6px',
        background: 'rgba(120,200,240,0.9)', borderRadius: '50%',
        pointerEvents: 'none', zIndex: 9999,
        transform: 'translate(-50%,-50%)',
        boxShadow: '0 0 10px rgba(120,200,240,0.6)',
      }} />
      <div ref={cursorRingRef} style={{
        position: 'fixed', width: '30px', height: '30px',
        border: '1px solid rgba(120,200,240,0.3)', borderRadius: '50%',
        pointerEvents: 'none', zIndex: 9998,
        transform: 'translate(-50%,-50%)',
      }} />
    </>
  )
}