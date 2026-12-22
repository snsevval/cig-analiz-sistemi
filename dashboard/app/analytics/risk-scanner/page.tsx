'use client'

import { useEffect, useMemo, useState, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { ArrowLeft, MapPin, AlertTriangle } from 'lucide-react'
import MapLibreScanner from '@/components/MapLibreScanner'
import { PageHeader, BarDivider, barStyle } from '@/components/theme/RedTheme'

function SnowCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let animId: number
    let W = window.innerWidth
    let H = window.innerHeight
    canvas.width = W
    canvas.height = H

    const flakes = Array.from({ length: 80 }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 1.6 + 0.5,
      speed: Math.random() * 0.35 + 0.08,
      drift: Math.random() * 0.25 - 0.12,
      opacity: Math.random() * 0.25 + 0.08,
      angle: Math.random() * Math.PI * 2,
      spin: (Math.random() - 0.5) * 0.012,
    }))

    function drawFlake(x: number, y: number, r: number, angle: number, opacity: number) {
      ctx!.save()
      ctx!.translate(x, y)
      ctx!.rotate(angle)
      ctx!.globalAlpha = opacity
      ctx!.strokeStyle = 'rgba(235,235,235,1)'
      ctx!.lineWidth = 0.5
      ctx!.lineCap = 'round'
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2
        const ax = Math.cos(a) * r * 4, ay = Math.sin(a) * r * 4
        ctx!.beginPath(); ctx!.moveTo(0, 0); ctx!.lineTo(ax, ay); ctx!.stroke()
        for (let b = 0.35; b <= 0.65; b += 0.3) {
          const bx = Math.cos(a) * r * 4 * b, by = Math.sin(a) * r * 4 * b
          const bl = r * 1.1
          const a1 = a + Math.PI / 3, a2 = a - Math.PI / 3
          ctx!.beginPath(); ctx!.moveTo(bx, by); ctx!.lineTo(bx + Math.cos(a1) * bl, by + Math.sin(a1) * bl); ctx!.stroke()
          ctx!.beginPath(); ctx!.moveTo(bx, by); ctx!.lineTo(bx + Math.cos(a2) * bl, by + Math.sin(a2) * bl); ctx!.stroke()
        }
      }
      ctx!.restore()
    }

    function tick() {
      ctx!.clearRect(0, 0, W, H)
      for (const f of flakes) {
        drawFlake(f.x, f.y, f.r, f.angle, f.opacity)
        f.y += f.speed; f.x += f.drift; f.angle += f.spin
        if (f.y > H + 10) { f.y = -10; f.x = Math.random() * W }
        if (f.x > W + 10) f.x = -10
        if (f.x < -10) f.x = W + 10
      }
      animId = requestAnimationFrame(tick)
    }
    tick()

    const onResize = () => {
      W = window.innerWidth; H = window.innerHeight
      canvas.width = W; canvas.height = H
    }
    window.addEventListener('resize', onResize)
    return () => { cancelAnimationFrame(animId); window.removeEventListener('resize', onResize) }
  }, [])

  return (
    <canvas ref={canvasRef} style={{
      position: 'fixed', inset: 0, zIndex: 1,
      pointerEvents: 'none', opacity: 0.5,
    }} />
  )
}

export default function RiskScannerPage() {
  const router = useRouter()
  const sp = useSearchParams()

  const latRaw = sp.get('lat')
  const lonRaw = sp.get('lon')
  const from = sp.get('from') || ''
  const to   = sp.get('to')   || ''

  const lat = useMemo(() => Number(latRaw), [latRaw])
  const lon = useMemo(() => Number(lonRaw), [lonRaw])
  const hasValidCoords = Number.isFinite(lat) && Number.isFinite(lon)

  const [picked, setPicked] = useState<any>(null)
  const [slopeWarning, setSlopeWarning] = useState(false)

  useEffect(() => {
    if (!hasValidCoords) router.replace('/analytics')
  }, [hasValidCoords, router])

  // Yeni bölge seçilince uyarıyı sıfırla
  useEffect(() => {
    setSlopeWarning(false)
  }, [picked])

  const mono  = "'Share Tech Mono', 'Courier New', monospace"
  const bebas = "'Bebas Neue', 'Impact', sans-serif"

  if (!hasValidCoords) {
    return (
      <div style={{ minHeight: '100vh', background: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ fontFamily: mono, fontSize: '0.65rem', letterSpacing: '0.2em', color: 'rgba(160,160,160,0.6)' }}>
          KOORDİNAT EKSİK · YÖNLENDİRİLİYOR...
        </p>
      </div>
    )
  }

  const slopeValue = picked ? Number(picked.slope) : 0
  const isValidSlope = slopeValue >= 25 && slopeValue <= 40

  return (
    <div style={{ position: 'relative', minHeight: '100vh', background: '#000000', fontFamily: mono }}>


      {/* ── HARİTA ── */}
      <MapLibreScanner
        lat={lat}
        lon={lon}
        onRiskZonesDetected={() => {}}
        onPointSelect={(point) => {
          setPicked(point)
          console.log('✅ onPointSelect:', point, { from, to })
        }}
      />

      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Share+Tech+Mono&display=swap');
        @keyframes fadeUp {
          from { opacity: 0; transform: translateY(12px); }
          to   { opacity: 1; transform: translateY(0); }
        }
        @keyframes drainBar {
          from { width: 100%; }
          to   { width: 0%; }
        }
      `}</style>
    </div>
  )
}