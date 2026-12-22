'use client'

import PageLoading from '@/components/PageLoading'
import { API_URL } from '@/lib/config'
import { snowpackApi } from '@/lib/snowpackApi'
import type { Station, DateRange } from '@/lib/snowpackApi'
import { useState, Suspense } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { EmailModal } from '@/components/snowpack-ui-test/EmailModal'
import { LoadingModal } from '@/components/LoadingModal'
import { ReportModal } from '@/components/ReportModal'
import { RED, bebas, sans, MountainArt, PageHeader, RedSwooshes, RedThemeStyles } from '@/components/theme/RedTheme'
import { ArrowRight } from 'lucide-react'
import { ProgressModal } from '@/components/snowpack-ui-test/ProgressModal'

type SmetStatus = 'not-started' | 'generating' | 'ready'
type SnowpackStatus = 'waiting' | 'running' | 'completed'
type NivizStatus = 'waiting' | 'ready'
type ReportStatus = 'waiting' | 'generating' | 'completed'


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
  const [progressStage,      setProgressStage]      = useState<'starting' | 'running' | 'saving' | 'done'>('starting')
  const [isNivizExpanded,    setIsNivizExpanded]    = useState(false)
  const [nivizLoading,       setNivizLoading]       = useState(false)
  const [screenshotUrl,      setScreenshotUrl]      = useState('')
  const [showLoadingModal,   setShowLoadingModal]   = useState(false)
  const [currentStep,        setCurrentStep]        = useState(1)
  const [smetStatus,         setSmetStatus]         = useState<SmetStatus>('not-started')
  const [snowpackStatus,     setSnowpackStatus]     = useState<SnowpackStatus>('waiting')
  const [nivizOpened,        setNivizOpened]        = useState(false)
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
    setProgressStage('starting'); setProgressMessage('Simülasyon başlatılıyor...')
    let polling = true
    try {
      const station: Station = { id: stationId, name: stationName, lat: stationLat, lon: stationLon, elevation: stationElevation }
      const dateRange: DateRange = { from: fromDate, to: toDate }
      // Gercek ilerleme: simulasyon calisirken backend'in PRO dosyasindan okudugu tarihi takip et
      const poll = async () => {
        while (polling) {
          try {
            const p = await snowpackApi.getProgress(smetId)
            if (polling && (p.stage === 'running' || p.stage === 'saving')) {
              setSimulationProgress(Math.floor(p.percent))
              setProgressStage(p.stage)
              if (p.stage === 'saving') setProgressMessage('Sonuç dosyaları kaydediliyor...')
              else if (p.current_date) {
                const [d, t] = p.current_date.split(' ')
                const [y, m, day] = d.split('-')
                setProgressMessage(`Simüle edilen zaman: ${day}.${m}.${y} ${t}`)
              } else setProgressMessage('Kar modeli başlatılıyor...')
            }
          } catch { /* backend mesgulse bir sonraki turda tekrar dene */ }
          await new Promise(r => setTimeout(r, 700))
        }
      }
      poll()
      const response = await snowpackApi.runSnowpack({ smetId, station, dateRange, endDate: toDate })
      polling = false
      setSimulationProgress(100); setProgressStage('done'); setProgressMessage('Simülasyon tamamlandı')
      if (response.success) {
        setSimulationId(response.simulationId)
        const results = await snowpackApi.pollSimulationStatus(response.simulationId)
        if (results.status === 'completed') { setShowProgressModal(false); setSnowpackStatus('completed'); setNivizStatus('ready'); setCurrentStep(3) }
        else throw new Error('Simülasyon başarısız')
      } else throw new Error(response.message || 'Snowpack çalıştırılamadı')
    } catch (err) { polling = false; setShowProgressModal(false); setError(err instanceof Error ? err.message : 'Simülasyon başarısız'); setSnowpackStatus('waiting') }
  }

  const handleOpenNiViz = async () => {
  if (nivizStatus !== 'ready' || !simulationId) return
  setNivizOpened(true)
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

  const goBack = () => router.push(`/analytics/risk-scanner?lat=${selectedLat}&lon=${selectedLon}&from=${fromDate}&to=${toDate}&station_name=${encodeURIComponent(stationName || '')}&selectedLat=${selectedLat}&selectedLon=${selectedLon}&slope=${slope}&aspect=${encodeURIComponent(aspect)}`)

  const steps: WorkStep[] = [
    {
      title: '1. SMET DOSYASI OLUŞTUR',
      text: 'Meteorolojik girdi dosyalarını hazırla.',
      state: smetStatus === 'ready' ? 'done' : smetStatus === 'generating' ? 'busy' : 'todo',
      status: smetStatus === 'ready' ? 'SMET Hazır' : smetStatus === 'generating' ? 'Oluşturuluyor…' : 'SMET Oluştur',
      enabled: smetStatus === 'not-started',
      onClick: handleGenerateSMET,
    },
    {
      title: '2. SNOWPACK MODELLE',
      text: 'SMET verisiyle simülasyonu çalıştır.',
      state: snowpackStatus === 'completed' ? 'done' : snowpackStatus === 'running' ? 'busy' : smetStatus === 'ready' ? 'todo' : 'locked',
      status: snowpackStatus === 'completed' ? 'Simülasyon Tamamlandı' : snowpackStatus === 'running' ? 'Simülasyon Çalışıyor…' : smetStatus === 'ready' ? 'Snowpack Çalıştır' : 'Önce SMET dosyası',
      enabled: smetStatus === 'ready' && snowpackStatus === 'waiting',
      onClick: handleRunSnowpack,
    },
    {
      title: '3. NİVİZ İLE GÖRSELLEŞTİR',
      text: 'Etkileşimli kar paketi profilini görüntüle.',
      state: nivizOpened ? 'done' : nivizStatus === 'ready' ? 'todo' : 'locked',
      status: nivizOpened ? 'NiViz Açıldı' : nivizStatus === 'ready' ? 'Profili indir ve NiViz\'de aç' : 'Önce simülasyon',
      enabled: nivizStatus === 'ready',
      onClick: handleOpenNiViz,
    },
  ]
  // Üç adım da bitince sağ altta ileri oku çıkar
  const allDone = snowpackStatus === 'completed' && nivizOpened && !!simulationId

  return (
    <div style={{ minHeight: '100vh', background: RED.bg, color: RED.text, fontFamily: sans, position: 'relative', overflowX: 'hidden' }}>
      <RedThemeStyles />
      <RedSwooshes />

      {/* Sol üst: konum ve tarih aralığı */}
      <div style={{ position: 'absolute', top: 28, left: 36, zIndex: 2, textAlign: 'left' }}>
        {stationName && <p style={{ margin: 0, fontSize: 15, fontWeight: 700, color: RED.text }}>{stationName}</p>}
        <p style={{ margin: '4px 0 0', fontSize: 14, fontWeight: 600, color: RED.text }}>{selectedLat.toFixed(4)}°K, {selectedLon.toFixed(4)}°D</p>
        <p style={{ margin: '2px 0 0', fontSize: 14, color: RED.dim }}>{fromDate || '—'} → {toDate || '—'}</p>
      </div>

      {/* İçerik ekranın ortasında: başlık üst barda olduğu için ayrıca yazılmaz */}
      <main style={{
        position: 'relative', zIndex: 1, maxWidth: 1000, minHeight: '100vh', margin: '0 auto', padding: '60px 24px 110px',
        display: 'flex', flexDirection: 'column', justifyContent: 'center',
      }}>
        <MountainArt width={420} style={{ margin: '0 auto 12px', maxWidth: '50%', height: 'auto' }} />

        <StepLine current={nivizOpened ? 4 : currentStep} steps={['SMET OLUŞTUR', 'SNOWPACK MODELLE', 'NİVİZ İLE GÖRSELLEŞTİR']} />

        {error && (
          <div style={{ margin: '0 0 20px', padding: '12px 16px', borderRadius: 10, background: RED.redSoft, border: `1px solid ${RED.red}` }}>
            <p style={{ margin: 0, fontSize: 14, color: '#b3121c' }}>⚠ {error}</p>
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 16 }}>
          {steps.map((s, i) => <WorkCard key={s.title} step={s} active={currentStep === i + 1 && s.state !== 'done'} />)}
        </div>

        {allDone && (
          <button type="button" onClick={handleNextToRiskScanner} aria-label="Risk analizine geç" title="Risk analizine geç"
            style={{
              position: 'fixed', right: 36, bottom: 36, zIndex: 20, width: 58, height: 58, borderRadius: '50%',
              display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer',
              background: '#b3121c', border: `2px solid ${RED.red}`, color: '#fff', boxShadow: RED.redGlow,
              animation: 'red-pop 0.35s ease-out',
            }}>
            <ArrowRight size={26} />
          </button>
        )}
      </main>

      {showProgressModal && <ProgressModal isOpen={showProgressModal} progress={simulationProgress} message={progressMessage} stage={progressStage} />}
      {showLoadingModal   && <LoadingModal isOpen={showLoadingModal} message="NIViz Önizlemesi Oluşturuluyor" />}
      {showReportModal && reportData && <ReportModal reportData={reportData} onClose={() => setShowReportModal(false)} />}
      {showEmailModal && <EmailModal onClose={() => setShowEmailModal(false)} />}
    </div>
  )
}

/* ── Adım çizgisi ve iş kartları ─────────────────────────────────────────── */

interface WorkStep {
  title: string
  text: string
  state: 'todo' | 'busy' | 'done' | 'locked'
  status: string
  enabled: boolean
  onClick: () => void
}

function StepLine({ current, steps }: { current: number; steps: string[] }) {
  return (
    <div style={{ position: 'relative', display: 'grid', gridTemplateColumns: `repeat(${steps.length}, 1fr)`, margin: '28px 0 32px' }}>
      {/* bağlantı çizgisi: tamamlanan kısım kırmızı */}
      <div style={{ position: 'absolute', top: 16, left: `${50 / steps.length}%`, right: `${50 / steps.length}%`, height: 2, background: 'rgba(17,17,20,0.12)' }}>
        <div style={{ height: '100%', width: `${Math.min(1, (current - 1) / (steps.length - 1)) * 100}%`, background: RED.red, boxShadow: RED.redGlow, transition: 'width 0.4s' }} />
      </div>
      {steps.map((label, i) => {
        const n = i + 1, active = n === current, done = n < current
        return (
          <div key={label} style={{ position: 'relative', textAlign: 'center' }}>
            <div style={{
              width: 32, height: 32, margin: '0 auto', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 14, fontWeight: 600, background: active ? RED.red : '#ffffff',
              border: `2px solid ${active || done ? RED.red : 'rgba(17,17,20,0.35)'}`,
              boxShadow: active ? RED.redGlow : 'none', color: active ? '#ffffff' : done ? RED.red : RED.text,
            }} title={label} aria-label={`${n}. ${label}`}>{done ? '✓' : n}</div>
          </div>
        )
      })}
    </div>
  )
}

const CARD_SHADOW = '0 6px 20px rgba(17,17,20,0.07)'

function WorkCard({ step, active }: { step: WorkStep; active: boolean }) {
  const statusColor = step.state === 'done' ? '#15803d' : step.state === 'busy' ? '#b45309' : step.state === 'locked' ? RED.faint : RED.red
  return (
    <button type="button" onClick={step.enabled ? step.onClick : undefined} disabled={!step.enabled}
      style={{
        position: 'relative', overflow: 'hidden', minHeight: 150, padding: '20px 22px 16px', borderRadius: 12, textAlign: 'left',
        display: 'flex', flexDirection: 'column', fontFamily: sans, color: RED.text,
        cursor: step.enabled ? 'pointer' : 'default',
        background: active ? 'linear-gradient(160deg, rgba(229,35,47,0.07), #ffffff 70%)' : '#ffffff',
        border: `1.5px solid ${active ? RED.red : RED.border}`,
        boxShadow: active ? RED.redGlow : CARD_SHADOW,
        transition: 'border-color 0.2s, box-shadow 0.2s',
      }}
      onMouseEnter={e => { if (step.enabled && !active) { e.currentTarget.style.borderColor = RED.red; e.currentTarget.style.boxShadow = RED.redGlow } }}
      onMouseLeave={e => { if (!active) { e.currentTarget.style.borderColor = RED.border; e.currentTarget.style.boxShadow = CARD_SHADOW } }}>
      <span style={{ fontSize: 16, fontWeight: 800, letterSpacing: '0.02em', lineHeight: 1.25 }}>{step.title}</span>
      <span style={{ fontSize: 13, color: RED.dim, marginTop: 8, lineHeight: 1.5 }}>{step.text}</span>
      <span style={{ marginTop: 'auto', paddingTop: 14, display: 'flex', alignItems: 'center', gap: 7, fontSize: 12, fontWeight: 600, color: statusColor, position: 'relative', zIndex: 1 }}>
        {step.state === 'busy'
          ? <span style={{ width: 13, height: 13, border: '2px solid rgba(180,83,9,0.25)', borderTopColor: '#b45309', borderRadius: '50%', animation: 'red-spin 0.8s linear infinite' }} />
          : <span style={{ width: 8, height: 8, borderRadius: '50%', background: statusColor }} />}
        {step.status}{step.enabled && step.state === 'todo' ? ' →' : ''}
      </span>
      <MountainArt width={190} style={{ position: 'absolute', right: -20, bottom: -16, opacity: 0.3, pointerEvents: 'none' }} />
    </button>
  )
}

export default function SnowpackAnalysisPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <SnowpackAnalysisContent />
    </Suspense>
  )
}
