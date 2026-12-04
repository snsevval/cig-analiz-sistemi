'use client'

import { API_URL } from '@/lib/config'
import { snowpackApi } from '@/lib/snowpackApi'
import type { Station, DateRange } from '@/lib/snowpackApi'
import { useState, Suspense, useEffect, useRef } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { StepProgress } from '@/components/snowpack-ui-test/StepProgress'
import { WorkflowCard } from '@/components/snowpack-ui-test/WorkflowCard'
import { EmailModal } from '@/components/snowpack-ui-test/EmailModal'
import { LoadingModal } from '@/components/LoadingModal'
import { ReportModal } from '@/components/ReportModal'
import { ArrowLeft, MapPin } from 'lucide-react'
import { ProgressModal } from '@/components/snowpack-ui-test/ProgressModal'

type SmetStatus = 'not-started' | 'generating' | 'ready'
type SnowpackStatus = 'waiting' | 'running' | 'completed'
type NivizStatus = 'waiting' | 'ready'
type ReportStatus = 'waiting' | 'generating' | 'completed'

const bebas = "'Bebas Neue', 'Courier New', monospace"
const mono  = "'Courier New', monospace"

// ── Snowflake Canvas ────────────────────────────────────────────────────────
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

    const COUNT = 120
    const flakes = Array.from({ length: COUNT }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 1.8 + 0.6,
      speed: Math.random() * 0.4 + 0.1,
      drift: Math.random() * 0.3 - 0.15,
      opacity: Math.random() * 0.35 + 0.1,
      angle: Math.random() * Math.PI * 2,
      spin: (Math.random() - 0.5) * 0.015,
    }))

    function drawFlake(x: number, y: number, r: number, angle: number, opacity: number) {
      ctx!.save()
      ctx!.translate(x, y)
      ctx!.rotate(angle)
      ctx!.globalAlpha = opacity
      ctx!.strokeStyle = 'rgba(200,235,255,1)'
      ctx!.lineWidth = 0.6
      ctx!.lineCap = 'round'
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2
        const ax = Math.cos(a) * r * 4
        const ay = Math.sin(a) * r * 4
        ctx!.beginPath(); ctx!.moveTo(0, 0); ctx!.lineTo(ax, ay); ctx!.stroke()
        for (let b = 0.35; b <= 0.65; b += 0.3) {
          const bx = Math.cos(a) * r * 4 * b
          const by = Math.sin(a) * r * 4 * b
          const bl = r * 1.2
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
        f.y += f.speed
        f.x += f.drift
        f.angle += f.spin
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
    <canvas
      ref={canvasRef}
      style={{ position: 'fixed', inset: 0, zIndex: 0, pointerEvents: 'none', opacity: 0.7}}
    />
  )
}

// ── Ana içerik ──────────────────────────────────────────────────────────────
function SnowpackAnalysisContent() {
  const searchParams = useSearchParams()
  const router = useRouter()

  const stationId        = searchParams.get('station')
  const stationName      = searchParams.get('stationName')
  const fromDate         = searchParams.get('from')
  const toDate           = searchParams.get('to')
  const stationLat       = parseFloat(searchParams.get('lat') || '0')
  const stationLon       = parseFloat(searchParams.get('lon') || '0')
  const stationElevation = parseInt(searchParams.get('elevation') || '0')
  const selectedLat      = parseFloat(searchParams.get('selectedLat') || searchParams.get('lat') || '0')
  const selectedLon      = parseFloat(searchParams.get('selectedLon') || searchParams.get('lon') || '0')
  const slope            = searchParams.get('slope') || '0'
  const aspect           = searchParams.get('aspect') || 'N/A'

  const [smetId,             setSmetId]             = useState<string | null>(null)
  const [simulationId,       setSimulationId]       = useState<string | null>(null)
  const [reportId,           setReportId]           = useState<string | null>(null)
  const [error,              setError]              = useState<string | null>(null)
  const [showProgressModal,  setShowProgressModal]  = useState(false)
  const [simulationProgress, setSimulationProgress] = useState(0)
  const [progressMessage,    setProgressMessage]    = useState('')
  const [isNivizExpanded,    setIsNivizExpanded]    = useState(false)
  const [nivizLoading,       setNivizLoading]       = useState(false)
  const [screenshotUrl,      setScreenshotUrl]      = useState('')
  const [showLoadingModal,   setShowLoadingModal]   = useState(false)
  const [currentStep,        setCurrentStep]        = useState(1)
  const [smetStatus,         setSmetStatus]         = useState<SmetStatus>('not-started')
  const [snowpackStatus,     setSnowpackStatus]     = useState<SnowpackStatus>('waiting')
  const [nivizStatus,        setNivizStatus]        = useState<NivizStatus>('waiting')
  const [reportStatus,       setReportStatus]       = useState<ReportStatus>('waiting')
  const [showEmailModal,     setShowEmailModal]     = useState(false)
  const [showReportModal,    setShowReportModal]    = useState(false)
  const [reportData,         setReportData]         = useState<any>(null)

  const handleGenerateSMET = async () => {
    if (!stationId || !stationName || !fromDate || !toDate) { setError('İstasyon veya tarih bilgisi eksik'); return }
    setSmetStatus('generating'); setError(null)
    try {
      const station: Station = { id: stationId, name: stationName, lat: stationLat, lon: stationLon, elevation: stationElevation }
      const dateRange: DateRange = { from: fromDate, to: toDate }
      const response = await snowpackApi.generateSmet({ station, dateRange })
      if (response.success) { setSmetId(response.smetId); setSmetStatus('ready'); setCurrentStep(2) }
      else throw new Error(response.message || 'SMET oluşturulamadı')
    } catch (err) { setError(err instanceof Error ? err.message : 'SMET oluşturulamadı'); setSmetStatus('not-started') }
  }

  const handleRunSnowpack = async () => {
    if (smetStatus !== 'ready' || !smetId || !stationId || !stationName || !fromDate || !toDate) return
    setSnowpackStatus('running'); setError(null); setShowProgressModal(true); setSimulationProgress(0)
    try {
      const station: Station = { id: stationId, name: stationName, lat: stationLat, lon: stationLon, elevation: stationElevation }
      const dateRange: DateRange = { from: fromDate, to: toDate }
      const steps = [
        { progress: 0,   message: 'Simülasyon başlatılıyor...' },
        { progress: 20,  message: 'SMET verisi yükleniyor...' },
        { progress: 40,  message: 'Başlangıç kar katmanları hesaplanıyor...' },
        { progress: 60,  message: 'Isı transferi hesaplanıyor...' },
        { progress: 80,  message: 'Kar oturması analiz ediliyor...' },
        { progress: 100, message: 'Sonuçlar tamamlanıyor...' },
      ]
      for (const s of steps) { setSimulationProgress(s.progress); setProgressMessage(s.message); await new Promise(r => setTimeout(r, 800)) }
      const response = await snowpackApi.runSnowpack({ smetId, station, dateRange, endDate: toDate })
      if (response.success) {
        setSimulationId(response.simulationId)
        const results = await snowpackApi.pollSimulationStatus(response.simulationId)
        if (results.status === 'completed') { setShowProgressModal(false); setSnowpackStatus('completed'); setNivizStatus('ready'); setCurrentStep(3) }
        else throw new Error('Simülasyon başarısız')
      } else throw new Error(response.message || 'Snowpack çalıştırılamadı')
    } catch (err) { setShowProgressModal(false); setError(err instanceof Error ? err.message : 'Simülasyon başarısız'); setSnowpackStatus('waiting') }
  }

  const handleOpenNiViz = async () => {
  if (nivizStatus !== 'ready' || !simulationId) return
  setIsNivizExpanded(true)
  setNivizLoading(false)
  setError(null)
  // PRO dosyasını indir
  const proUrl = `${API_URL}/api/snowpack/pro/${simulationId}`
  const link = document.createElement('a')
  link.href = proUrl
  link.download = `snowpack_${simulationId}.pro`
  link.click()
  // NiViz'e yönlendir
  setTimeout(() => {
    window.open('https://run.niviz.org', '_blank')
  }, 1000)
}

  const handleNextToRiskScanner = () => {
    if (snowpackStatus !== 'completed' || !simulationId) return
    const params = new URLSearchParams({ simulation_id: simulationId, station_name: stationName || 'Bilinmeyen', lat: selectedLat.toString(), lon: selectedLon.toString(), slope, aspect, from: fromDate || '', to: toDate || '', station_lat: stationLat.toString(), station_lon: stationLon.toString() })
    router.push(`/analytics/risk-calculation?${params.toString()}`)
  }

  const handleGenerateReport = async () => {
    if (!simulationId || !stationName || !fromDate || !toDate) return
    setReportStatus('generating'); setError(null); setShowLoadingModal(true)
    try {
      const response = await fetch(`${API_URL}/api/reports/generate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ simulation_id: simulationId, station_name: stationName, start_date: fromDate, end_date: toDate, latitude: stationLat, longitude: stationLon }) })
      const data = await response.json()
      if (data.success) { setReportData(data); setReportStatus('completed'); setShowLoadingModal(false); setShowReportModal(true) }
      else throw new Error('Rapor oluşturulamadı')
    } catch (err) { setShowLoadingModal(false); setError(err instanceof Error ? err.message : 'Rapor oluşturulamadı'); setReportStatus('waiting') }
  }

  const divider = <div style={{ width: '1px', height: '14px', background: 'rgba(100, 180, 220, 0.92)', flexShrink: 0 }} />

  return (
    <div className="min-h-screen text-slate-100 overflow-x-hidden" style={{ background: '#53565b', fontFamily: mono, position: 'relative' }}>

      <SnowCanvas />

      {/* ── HEADER — tam genişlik pill ─────────────────────────────────── */}
      <div style={{ position: 'fixed', top: 0, left: 0, right: 0, zIndex: 50, padding: '0.75rem 1rem' }}>
        <div style={{
          background: 'rgba(0,0,0,0.90)',
          backdropFilter: 'blur(14px)',
          WebkitBackdropFilter: 'blur(14px)',
          border: '1px solid rgba(100,180,220,0.12)',
          borderRadius: '12px',
          padding: '0 1.25rem',
          height: '52px',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        }}>

          {/* ── SOL ── */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.9rem' }}>

            {/* Geri butonu */}
            <button
              onClick={() => router.push(`/analytics/risk-scanner?lat=${selectedLat}&lon=${selectedLon}&from=${fromDate}&to=${toDate}&station_name=${encodeURIComponent(stationName || '')}&selectedLat=${selectedLat}&selectedLon=${selectedLon}&slope=${slope}&aspect=${encodeURIComponent(aspect)}`)}
              style={{
                display: 'flex', alignItems: 'center', gap: '0.4rem',
                background: 'none', border: '1px solid rgba(100,180,220,0.12)',
                borderRadius: '6px', padding: '4px 10px', cursor: 'pointer',
                color: 'rgba(160,210,235,0.6)',
                fontFamily: bebas, fontSize: '0.82rem', letterSpacing: '0.28em',
                transition: 'all 0.3s', whiteSpace: 'nowrap',
              }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(100,180,220,0.3)'; e.currentTarget.style.color = 'rgba(200,235,255,0.9)' }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(100,180,220,0.12)'; e.currentTarget.style.color = 'rgba(160,210,235,0.6)' }}
            >
              <ArrowLeft size={12} />
              GERİ
            </button>

            {divider}

            {/* Logo */}
            <svg width="28" height="20" viewBox="0 0 80 60" fill="none" style={{ opacity: 0.8, filter: 'drop-shadow(0 0 5px rgba(120,200,240,0.35))', flexShrink: 0 }}>
              <polyline points="52,48 68,18 84,48" stroke="rgba(120,200,240,0.35)" strokeWidth="1.5" strokeLinejoin="round" />
              <polyline points="4,48 28,8 44,32"   stroke="rgba(160,220,245,0.9)"  strokeWidth="1.8" strokeLinejoin="round" />
              <polyline points="44,32 58,14 76,48"  stroke="rgba(160,220,245,0.9)"  strokeWidth="1.8" strokeLinejoin="round" />
              <polyline points="24,14 28,8 32,14"   stroke="rgba(220,240,255,0.95)" strokeWidth="1.5" strokeLinejoin="round" />
              <polyline points="54,20 58,14 62,20"  stroke="rgba(220,240,255,0.95)" strokeWidth="1.5" strokeLinejoin="round" />
            </svg>

            {/* Başlık + koordinat */}
            <div>
              <p style={{ fontFamily: bebas, fontSize: '1rem', letterSpacing: '0.28em', color: 'rgba(200,225,245,0.9)', textTransform: 'uppercase', lineHeight: 1, whiteSpace: 'nowrap' }}>
                — Snowpack Analizi —
              </p>
              <p style={{ fontFamily: mono, fontSize: '0.48rem', color: 'rgba(140,180,210,0.55)', letterSpacing: '0.12em', marginTop: '3px', whiteSpace: 'nowrap' }}>
                {selectedLat.toFixed(4)}°K · {selectedLon.toFixed(4)}°D · {fromDate || '—'} → {toDate || '—'}
              </p>
            </div>
          </div>

          {/* ── SAĞ ── */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.9rem' }}>

            {/* İstasyon adı */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <MapPin size={12} style={{ color: 'rgba(34,211,238,0.7)', flexShrink: 0 }} />
              <span style={{ fontFamily: bebas, fontSize: '0.85rem', letterSpacing: '0.1em', color: 'rgba(200,235,255,0.9)', whiteSpace: 'nowrap' }}>
                {stationName || 'Bilinmeyen İstasyon'}
              </span>
            </div>

            {divider}

            {/* Eğim */}
            <span style={{ fontFamily: mono, fontSize: '0.58rem', color: 'rgba(160,210,235,0.65)', whiteSpace: 'nowrap' }}>
              {slope}°
            </span>

            {divider}

            {/* Yön */}
            <span style={{ fontFamily: mono, fontSize: '0.58rem', color: 'rgba(160,210,235,0.65)', whiteSpace: 'nowrap' }}>
              {aspect}
            </span>

            {divider}

            {/* Adım rozeti */}
            <div style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem',
              padding: '4px 10px',
              background: 'rgba(34,211,238,0.06)',
              border: '1px solid rgba(34,211,238,0.2)',
              borderRadius: '6px',
            }}>
              <div style={{ width: '5px', height: '5px', borderRadius: '50%', background: 'rgba(34,211,238,0.9)', animation: 'pulse-dot 2s infinite', flexShrink: 0 }} />
              <span style={{ fontFamily: bebas, fontSize: '0.82rem', letterSpacing: '0.22em', color: 'rgba(34,211,238,0.8)', whiteSpace: 'nowrap' }}>
                Adım {currentStep}/3
              </span>
            </div>

          </div>
        </div>
      </div>

      {/* ── MAIN ─────────────────────────────────────────────────────────── */}
      <main style={{
        paddingTop: '5.5rem',
        paddingBottom: '3rem',
        display: 'flex',
        justifyContent: 'center',
        transform: 'scale(0.75)',
        transformOrigin: 'top center',
        position: 'relative',
        zIndex: 1,
      }}>
        <div style={{ width: '100%', maxWidth: '1100px', padding: '0 1.5rem' }}>
          <StepProgress currentStep={currentStep} />

          {error && (
            <div style={{ marginBottom: '1.5rem', padding: '0.75rem 1rem', background: 'rgba(239,68,68,0.07)', border: '1px solid rgba(239,68,68,0.2)', borderRadius: '8px' }}>
              <p style={{ fontSize: '0.7rem', color: 'rgba(239,68,68,0.8)', letterSpacing: '0.05em' }}>⚠ {error}</p>
            </div>
          )}

          <div style={{ marginTop: '2rem' }}>
            <WorkflowCard
              smetStatus={smetStatus}
              snowpackStatus={snowpackStatus}
              nivizStatus={nivizStatus}
              reportStatus={reportStatus}
              onGenerateSMET={handleGenerateSMET}
              onRunSnowpack={handleRunSnowpack}
              onOpenNiViz={handleOpenNiViz}
              onNextToRiskScanner={handleNextToRiskScanner}
              onGenerateReport={handleGenerateReport}
              onSendEmail={() => setShowEmailModal(true)}
              nivizExpanded={isNivizExpanded}
              nivizLoading={nivizLoading}
              screenshotUrl={screenshotUrl}
              simulationId={simulationId}
              onToggleNiviz={() => setIsNivizExpanded(v => !v)}
            />
          </div>
        </div>
      </main>

      {showProgressModal && <ProgressModal isOpen={showProgressModal} progress={simulationProgress} message={progressMessage} />}
      {showLoadingModal   && <LoadingModal isOpen={showLoadingModal} message="NIViz Önizlemesi Oluşturuluyor" />}
      {showReportModal && reportData && <ReportModal reportData={reportData} onClose={() => setShowReportModal(false)} />}
      {showEmailModal && <EmailModal onClose={() => setShowEmailModal(false)} />}

      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&display=swap');
        @keyframes pulse-dot {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.35; transform: scale(0.65); }
        }
      `}</style>
    </div>
  )
}

export default function SnowpackAnalysisPage() {
  return (
    <Suspense fallback={
      <div style={{ minHeight: '100vh', background: '#000000', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ color: 'rgba(120,160,200,0.6)', fontFamily: "'Courier New', monospace", fontSize: '0.7rem', letterSpacing: '0.2em' }}>YÜKLENİYOR...</p>
      </div>
    }>
      <SnowpackAnalysisContent />
    </Suspense>
  )
}
