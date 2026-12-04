'use client'

import { API_URL } from '@/lib/config'
import { Suspense, useEffect, useState, useRef } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { ArrowLeft, MapPin, FileText, Loader2, RotateCcw } from 'lucide-react'
import RiskCharts from '@/components/RiskCharts'


const mono  = "'Share Tech Mono', 'Courier New', monospace"
const bebas = "'Bebas Neue', 'Impact', sans-serif"


interface RiskData {
  timestamp: string
  risk_score: number
  risk_level: string
  hs_cm: number
  temperature: number
  wind_speed: number
  hs_change_24h: number
  risk_structural: number
  risk_loading: number
  risk_trigger: number
  risk_terrain: number
  risk_aspect: number
}

interface RiskSummary {
  total_hours: number
  max_risk_score: number
  avg_risk_score: number
  high_risk_hours: number
  risk_distribution: {
    very_low: number
    low: number
    moderate: number
    high: number
    very_high: number
  }
}

// ── Kar Taneleri ──────────────────────────────────────────────────────────────
function SnowCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    let animId: number
    let W = window.innerWidth, H = window.innerHeight
    canvas.width = W; canvas.height = H
    const flakes = Array.from({ length: 100 }, () => ({
      x: Math.random() * W, y: Math.random() * H,
      r: Math.random() * 1.8 + 0.5, speed: Math.random() * 0.4 + 0.1,
      drift: Math.random() * 0.25 - 0.12, opacity: Math.random() * 0.3 + 0.08,
      angle: Math.random() * Math.PI * 2, spin: (Math.random() - 0.5) * 0.013,
    }))
    function drawFlake(x: number, y: number, r: number, angle: number, opacity: number) {
      ctx!.save(); ctx!.translate(x, y); ctx!.rotate(angle)
      ctx!.globalAlpha = opacity; ctx!.strokeStyle = 'rgba(200,235,255,1)'
      ctx!.lineWidth = 0.55; ctx!.lineCap = 'round'
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2
        const ax = Math.cos(a) * r * 4, ay = Math.sin(a) * r * 4
        ctx!.beginPath(); ctx!.moveTo(0, 0); ctx!.lineTo(ax, ay); ctx!.stroke()
        for (let b = 0.35; b <= 0.65; b += 0.3) {
          const bx = Math.cos(a) * r * 4 * b, by = Math.sin(a) * r * 4 * b, bl = r * 1.1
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
    const onResize = () => { W = window.innerWidth; H = window.innerHeight; canvas.width = W; canvas.height = H }
    window.addEventListener('resize', onResize)
    return () => { cancelAnimationFrame(animId); window.removeEventListener('resize', onResize) }
  }, [])
  return <canvas ref={canvasRef} style={{ position: 'fixed', inset: 0, zIndex: 0, pointerEvents: 'none', opacity: 0.4 }} />
}

// ── Ana içerik ────────────────────────────────────────────────────────────────
function RiskCalculationContent() {
  const searchParams = useSearchParams()
  const router = useRouter()

  const stationName = searchParams.get('station_name')
  const lat = searchParams.get('lat')
  const lon = searchParams.get('lon')
  const slope = searchParams.get('slope')
  const aspect = searchParams.get('aspect')
  const from = searchParams.get('from')
  const to = searchParams.get('to')
  const simulationId = searchParams.get('simulation_id')

  const [isLoading, setIsLoading] = useState(true)
  const [isReportLoading, setIsReportLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [riskData, setRiskData] = useState<RiskData[]>([])
  const [proData, setProData] = useState<any[]>([])
  const [riskSummary, setRiskSummary] = useState<RiskSummary | null>(null)
  const [cacheKey, setCacheKey] = useState<string | null>(null)
  const [showDaySelector, setShowDaySelector] = useState(false)
  const [criticalDays, setCriticalDays] = useState<any[]>([])




  useEffect(() => {
    if (!lat || !lon || !from || !to) { setError('Eksik parametreler'); setIsLoading(false); return }
    fetchRiskAnalysis()
  }, [lat, lon, from, to])

const fetchRiskAnalysis = async () => {
  try {
    setIsLoading(true); setError(null)
    
    // 1. Async job başlat
    const jobResponse = await fetch(`${API_URL}/api/risk/analyze-v3-async`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ latitude: parseFloat(lat!), longitude: parseFloat(lon!), start_date: from, end_date: to, simulation_id: simulationId }),
    })
    const jobData = await jobResponse.json()
    const jobId = jobData.job_id

    console.log('Job data:', jobData)
    if (!jobId) throw new Error('Job ID alınamadı: ' + JSON.stringify(jobData))
    
    // 2. Polling - her 3 saniyede kontrol et
    for (let i = 0; i < 60; i++) {
      await new Promise(r => setTimeout(r, 3000))
      const statusResponse = await fetch(`${API_URL}/api/risk/job/${jobId}`)
      const statusData = await statusResponse.json()
      
      if (statusData.status === 'completed') {
        const data = statusData.data
        const transformed = (data.risk_data || []).map((item: any) => ({
          ...item,
          risk_score: item.risk_score_v3_0_100 / 10 || 0,
          risk_level: item.risk_level_v3 || 'Bilinmiyor',
          risk_structural: (item.S_snowpack_instability_v3 || 0) * 10,
          risk_loading: (item.loading_snow_v3 || 0) * 10,
          risk_trigger: (item.M_meteo_trigger_v3 || 0) * 10,
          risk_terrain: 0, risk_aspect: 0,
        }))
        setRiskData(transformed); setProData(data.pro_data || [])
        setRiskSummary(data.risk_summary || null); setIsLoading(false)
        setCacheKey(data.cache_key || null)
        return
      }
      
      if (statusData.status === 'failed') {
        throw new Error(statusData.error || 'Risk analizi başarısız')
      }
    }
    
    throw new Error('Zaman aşımı - lütfen tekrar deneyin')
    
  } catch (err: any) { setError(err.message || 'Risk analizi başarısız oldu'); setIsLoading(false) }
}
const handleGenerateReport = async () => {
  try {
    setIsReportLoading(true)
    setError(null)

    // 1. Kritik günleri al
    const response = await fetch(`${API_URL}/api/reports/get-critical-days`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        risk_data: riskData,
        threshold: 80
      })
    })

    const data = await response.json()

    if (!data.success) {
      throw new Error('Kritik günler alınamadı')
    }

    if (data.critical_days.length === 0) {
      alert('❌ Risk ≥80 olan gün bulunamadı. Rapor oluşturulamaz.')
      setIsReportLoading(false)
      return
    }

    // 2. Modal'ı göster
    setCriticalDays(data.critical_days)
    setShowDaySelector(true)
    setIsReportLoading(false)

  } catch (err: any) {
    alert('❌ Kritik günler alınamadı: ' + err.message)
    setError(err.message)
    setIsReportLoading(false)
  }
}

// YENİ FONKSİYON: Kullanıcı gün seçince
const handleDaySelected = async (selectedDate: string) => {
  setShowDaySelector(false)
  setIsReportLoading(true)

  try {
    // Grafikleri yakala (eski kod - aynı kalsın)
    let chartImages = { componentBreakdown: null as string | null }
    
    try {
      const html2canvas = (await import('html2canvas')).default
      const containerElement = document.querySelector('#chart-component-breakdown')
      if (containerElement) {
        const container = containerElement as HTMLElement
        const svg = container.querySelector('svg') as SVGElement
        if (svg) {
          const areaElements = svg.querySelectorAll('.recharts-area-area')
          const lineElements = svg.querySelectorAll('.recharts-line-curve')
          const textElements = svg.querySelectorAll('text, tspan')
          const gridLines = svg.querySelectorAll('.recharts-cartesian-grid line')
          
          const orig = {
            containerBg: container.style.backgroundColor,
            svgBg: svg.style.backgroundColor,
            areaOpacities: Array.from(areaElements).map(el => (el as SVGElement).getAttribute('fill-opacity')),
            lineWidths: Array.from(lineElements).map(el => (el as SVGElement).getAttribute('stroke-width')),
            textFills: Array.from(textElements).map(el => (el as SVGElement).getAttribute('fill')),
            gridStrokes: Array.from(gridLines).map(el => (el as SVGElement).getAttribute('stroke')),
          }
          
          container.style.backgroundColor = '#ffffff'
          svg.style.backgroundColor = '#ffffff'
          areaElements.forEach(el => {
            const c = parseFloat((el as SVGElement).getAttribute('fill-opacity') || '0.2')
            ;(el as SVGElement).setAttribute('fill-opacity', String(c * 2))
          })
          lineElements.forEach(el => {
            const c = parseFloat((el as SVGElement).getAttribute('stroke-width') || '2')
            ;(el as SVGElement).setAttribute('stroke-width', String(c + 1))
          })
          textElements.forEach(el => {
            const f = (el as SVGElement).getAttribute('fill')
            if (!f || f === '#ffffff' || f.includes('rgb(255') || f.includes('white')) {
              (el as SVGElement).setAttribute('fill', '#000000')
            } else {
              (el as SVGElement).setAttribute('fill', '#1f2937')
            }
          })
          gridLines.forEach(el => {
            (el as SVGElement).setAttribute('stroke', '#d1d5db')
          })
          
          await new Promise(r => setTimeout(r, 100))
          const canvas = await html2canvas(container, { scale: 2, backgroundColor: '#ffffff', logging: false })
          chartImages.componentBreakdown = canvas.toDataURL('image/png')
          
          // Geri al
          container.style.backgroundColor = orig.containerBg
          svg.style.backgroundColor = orig.svgBg
          areaElements.forEach((el, i) => {
            if (orig.areaOpacities[i]) (el as SVGElement).setAttribute('fill-opacity', orig.areaOpacities[i]!)
          })
          lineElements.forEach((el, i) => {
            if (orig.lineWidths[i]) (el as SVGElement).setAttribute('stroke-width', orig.lineWidths[i]!)
          })
          textElements.forEach((el, i) => {
            if (orig.textFills[i]) (el as SVGElement).setAttribute('fill', orig.textFills[i]!)
          })
          gridLines.forEach((el, i) => {
            if (orig.gridStrokes[i]) (el as SVGElement).setAttribute('stroke', orig.gridStrokes[i]!)
          })
        }
      }
    } catch (err) {
      console.warn('⚠️ Grafik yakalama başarısız:', err)
    }

    // Seçilen gün ±1 gün (3 gün)
    const selectedDateOnly = selectedDate.split('T')[0]
    const mainDate = new Date(selectedDateOnly + 'T00:00:00')
    const prevDate = new Date(mainDate)
    prevDate.setDate(prevDate.getDate() - 1)
    const nextDate = new Date(mainDate)
    nextDate.setDate(nextDate.getDate() + 1)

    const threeDayData = riskData.filter(d => {
      const itemDate = new Date(d.timestamp)
      return itemDate >= prevDate && itemDate < new Date(nextDate.getTime() + 86400000)
    })

    console.log(`📊 ${threeDayData.length} saat gönderiliyor`)


    // Tek gün raporu oluştur
    const response = await fetch(`${API_URL}/api/reports/generate-single-day`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        selected_date: selectedDate,
        risk_data: threeDayData,
        pro_data: proData,
        risk_summary: riskSummary,
        station_name: stationName || 'Risk Analizi',
        start_date: from,
        end_date: to,
        latitude: parseFloat(lat!),
        longitude: parseFloat(lon!),
        slope: parseFloat(slope || '0'),
        aspect_name: aspect || 'Bilinmeyen',
        chart_images: chartImages,
        simulation_id: simulationId,
      }),
    })

    const data = await response.json()

    if (data.success) {
      console.log('✅ Tek gün raporu hazır:', data)
      
      // PDF'i otomatik indir
      if (data.pdf_url) {
        const link = document.createElement('a')
        link.href = `${API_URL}${data.pdf_url}`
        link.download = data.pdf_filename || 'rapor.pdf'
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
      }
      
      alert('✅ Rapor oluşturuldu ve indiriliyor!')
    }else {
      throw new Error(data.message || 'Rapor oluşturulamadı')
    }

  } catch (err: any) {
    alert('❌ Rapor oluşturulamadı: ' + err.message)
    setError(err.message)
  } finally {
    setIsReportLoading(false)
  }
}

  const handleGoToSimulation = () => {
    const params = new URLSearchParams({ lat: lat!, lon: lon! })
    window.open(`/analytics/simulation?${params.toString()}`, '_blank')
  }

  // ── Yükleniyor ──────────────────────────────────────────────────────────────
  if (isLoading) {
    return (
      <div style={{ minHeight: '100vh', background: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: mono }}>
        <SnowCanvas />
        <div style={{ textAlign: 'center', position: 'relative', zIndex: 1 }}>
          <div style={{ width: '48px', height: '48px', borderRadius: '50%', border: '2px solid transparent', borderBottomColor: 'rgba(0,229,255,0.8)', animation: 'spin 0.9s linear infinite', margin: '0 auto 1.25rem' }} />
          <p style={{ fontFamily: bebas, fontSize: '0.85rem', letterSpacing: '0.25em', color: 'rgba(120,160,200,0.6)', textTransform: 'uppercase' }}>Risk Analizi Yapılıyor...</p>
        </div>
        <style jsx global>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    )
  }

  // ── Hata ───────────────────────────────────────────────────────────────────
  if (error) {
    return (
      <div style={{ minHeight: '100vh', background: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1.5rem', fontFamily: mono }}>
        <SnowCanvas />
        <div style={{ position: 'relative', zIndex: 1, background: 'rgba(239,68,68,0.07)', border: '1px solid rgba(239,68,68,0.2)', borderRadius: '12px', padding: '1.75rem', width: '100%', maxWidth: '420px' }}>
          <p style={{ fontFamily: bebas, fontSize: '0.75rem', letterSpacing: '0.2em', color: 'rgba(239,68,68,0.85)', textTransform: 'uppercase', marginBottom: '0.5rem' }}>Hata</p>
          <p style={{ fontSize: '0.75rem', color: 'rgba(200,225,245,0.8)', marginBottom: '1.25rem' }}>{error}</p>
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <button onClick={() => router.back()} style={{ flex: 1, padding: '0.6rem', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(100,180,220,0.1)', borderRadius: '8px', cursor: 'pointer', color: 'rgba(160,210,235,0.6)', fontFamily: bebas, fontSize: '0.7rem', letterSpacing: '0.2em', textTransform: 'uppercase' }}>← Geri</button>
            <button onClick={fetchRiskAnalysis} style={{ flex: 1, padding: '0.6rem', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)', borderRadius: '8px', cursor: 'pointer', color: 'rgba(239,68,68,0.85)', fontFamily: bebas, fontSize: '0.7rem', letterSpacing: '0.2em', textTransform: 'uppercase' }}>
              <RotateCcw size={11} style={{ display: 'inline', marginRight: '0.3rem' }} /> Tekrar Dene
            </button>
          </div>
        </div>
      </div>
    )
  }

  // ── Ana sayfa ───────────────────────────────────────────────────────────────
  return (
    <div style={{ minHeight: '100vh', background: '#000000', color: 'rgba(200,225,245,0.9)', fontFamily: mono, position: 'relative' }}>
      <SnowCanvas />

      {/* ── HEADER ─────────────────────────────────────────────────────── */}
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, zIndex: 30 }}>
        <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '1rem 1.5rem' }}>
          <div style={{
            background: 'rgba(0,0,0,0.88)',
            backdropFilter: 'blur(10px)',
            WebkitBackdropFilter: 'blur(10px)',
            border: '1px solid rgba(100,180,220,0.1)',
            borderRadius: '12px',
            padding: '0 1.25rem',
            height: '52px',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          }}>

            {/* Sol */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
              <button
                onClick={() => router.back()}
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.4rem',
                  background: 'none', border: '1px solid rgba(100,180,220,0.12)',
                  borderRadius: '6px', padding: '4px 10px', cursor: 'pointer',
                  color: 'rgba(160,210,235,0.6)',
                  fontFamily: bebas, fontSize: '0.82rem', letterSpacing: '0.28em',
                  transition: 'all 0.3s',
                }}
                onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(100,180,220,0.3)'; e.currentTarget.style.color = 'rgba(200,235,255,0.9)' }}
                onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(100,180,220,0.12)'; e.currentTarget.style.color = 'rgba(160,210,235,0.6)' }}
              >
                <ArrowLeft size={12} /> GERİ
              </button>

              <div style={{ width: '1px', height: '14px', background: 'rgba(100,180,220,0.1)' }} />

              {/* Dağ logosu */}
              <svg width="28" height="20" viewBox="0 0 80 60" fill="none" style={{ opacity: 0.8, filter: 'drop-shadow(0 0 5px rgba(120,200,240,0.35))' }}>
                <polyline points="52,48 68,18 84,48" stroke="rgba(120,200,240,0.35)" strokeWidth="1.5" strokeLinejoin="round" />
                <polyline points="4,48 28,8 44,32"   stroke="rgba(160,220,245,0.9)"  strokeWidth="1.8" strokeLinejoin="round" />
                <polyline points="44,32 58,14 76,48"  stroke="rgba(160,220,245,0.9)"  strokeWidth="1.8" strokeLinejoin="round" />
                <polyline points="24,14 28,8 32,14"   stroke="rgba(220,240,255,0.95)" strokeWidth="1.5" strokeLinejoin="round" />
                <polyline points="54,20 58,14 62,20"  stroke="rgba(220,240,255,0.95)" strokeWidth="1.5" strokeLinejoin="round" />
              </svg>

              <div>
                <p style={{ fontFamily: bebas, fontSize: '1rem', letterSpacing: '0.28em', color: 'rgba(200,225,245,0.9)', textTransform: 'uppercase' }}>
                  — Risk Hesaplama —
                </p>
                <p style={{ fontFamily: mono, fontSize: '0.5rem', color: 'rgba(120,160,200,0.45)', letterSpacing: '0.12em', marginTop: '1px' }}>
                  {lat && parseFloat(lat).toFixed(4)}°K · {lon && parseFloat(lon).toFixed(4)}°D · {from || '—'} → {to || '—'}
                </p>
              </div>
            </div>

            {/* Sağ */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>

              {/* İstasyon / konum bilgisi */}
              {stationName && (
                <>
                  <MapPin size={12} style={{ color: 'rgba(34,211,238,0.7)' }} />
                  <span style={{ fontFamily: mono, fontSize: '0.5rem', color: 'rgba(120,160,200,0.5)', letterSpacing: '0.12em', textTransform: 'uppercase' }}>
                    İstasyon:
                  </span>
                  <span style={{ fontFamily: bebas, fontSize: '0.85rem', letterSpacing: '0.1em', color: 'rgba(200,235,255,0.9)' }}>
                    {stationName}
                  </span>
                  <div style={{ width: '1px', height: '12px', background: 'rgba(100,180,220,0.12)' }} />
                </>
              )}

              {slope && (
                <>
                  <span style={{ fontFamily: mono, fontSize: '0.58rem', color: 'rgba(160,210,235,0.6)' }}>
                    {parseFloat(slope).toFixed(1)}°
                  </span>
                  <div style={{ width: '1px', height: '12px', background: 'rgba(100,180,220,0.12)' }} />
                  <span style={{ fontFamily: mono, fontSize: '0.58rem', color: 'rgba(160,210,235,0.6)' }}>
                    {aspect}
                  </span>
                  <div style={{ width: '1px', height: '12px', background: 'rgba(100,180,220,0.12)' }} />
                </>
              )}

              {/* Simülasyona Geç */}
              <button
                onClick={handleGoToSimulation}
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.45rem',
                  padding: '4px 12px',
                  background: 'rgba(34,211,238,0.08)',
                  border: '1px solid rgba(34,211,238,0.28)',
                  borderRadius: '6px', cursor: 'pointer',
                  color: 'rgba(34,211,238,0.85)',
                  fontFamily: bebas, fontSize: '0.78rem', letterSpacing: '0.18em',
                  textTransform: 'uppercase', transition: 'all 0.25s',
                }}
                onMouseEnter={e => { e.currentTarget.style.background = 'rgba(34,211,238,0.18)'; e.currentTarget.style.borderColor = 'rgba(34,211,238,0.5)' }}
                onMouseLeave={e => { e.currentTarget.style.background = 'rgba(34,211,238,0.08)'; e.currentTarget.style.borderColor = 'rgba(34,211,238,0.28)' }}
              >
                <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="5,3 19,12 5,21" />
                </svg>
                Simülasyon
              </button>

              {/* Rapor Oluştur */}
              <button onClick={handleGenerateReport} disabled={isReportLoading} style={{
                display: 'flex', alignItems: 'center', gap: '0.45rem',
                padding: '4px 12px',
                background: isReportLoading ? 'rgba(251,146,60,0.06)' : 'rgba(251,146,60,0.1)',
                border: '1px solid rgba(251,146,60,0.35)',
                borderRadius: '6px', cursor: isReportLoading ? 'not-allowed' : 'pointer',
                color: 'rgba(251,146,60,0.9)',
                fontFamily: bebas, fontSize: '0.78rem', letterSpacing: '0.18em',
                textTransform: 'uppercase', transition: 'all 0.25s',
                opacity: isReportLoading ? 0.6 : 1,
              }}
                onMouseEnter={e => !isReportLoading && (e.currentTarget.style.background = 'rgba(251,146,60,0.2)')}
                onMouseLeave={e => !isReportLoading && (e.currentTarget.style.background = 'rgba(251,146,60,0.1)')}
              >
                {isReportLoading
                  ? <><Loader2 size={11} style={{ animation: 'spin 0.9s linear infinite' }} /> Oluşturuluyor</>
                  : <><FileText size={11} /> Rapor</>}
              </button>

            </div>
          </div>
        </div>
      </div>

      {/* ── MAIN ───────────────────────────────────────────────────────────── */}
      <main style={{ maxWidth: '1280px', margin: '0 auto', padding: '6rem 1.5rem 2rem', position: 'relative', zIndex: 1 }}>
        {riskData.length > 0 && (
          <RiskCharts
            riskData={riskData}
            slope={parseFloat(slope || '0')}
            aspectName={aspect || 'Bilinmeyen'}
            proData={proData}
          />
        )}
       {/* Kritik Gün Seçici Modal */}
      {showDaySelector && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.9)',
          backdropFilter: 'blur(8px)',
          zIndex: 50,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '2rem'
        }}>
          <div style={{
            background: 'rgba(15,20,30,0.98)',
            border: '1px solid rgba(100,180,220,0.15)',
            borderRadius: '20px',
            maxWidth: '900px',
            width: '100%',
            maxHeight: '85vh',
            overflow: 'auto',
            padding: '2.5rem',
            position: 'relative'
          }}>
            {/* Header */}
            <div style={{ marginBottom: '2rem', textAlign: 'center' }}>
              <h2 style={{
                fontFamily: bebas,
                fontSize: '1.8rem',
                letterSpacing: '0.2em',
                color: 'rgba(200,235,255,0.95)',
                marginBottom: '0.5rem'
              }}>
                — HANGİ GÜN İÇİN RAPOR OLUŞTURULSUN? —
              </h2>
              <p style={{
                fontFamily: mono,
                fontSize: '0.65rem',
                color: 'rgba(120,160,200,0.5)',
                letterSpacing: '0.1em',
                textTransform: 'uppercase'
              }}>
                Seçtiğiniz gün için detaylı analiz oluşturulacak
              </p>
            </div>

            {/* Gün grid'i */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))',
              gap: '1rem',
              marginBottom: '2rem'
            }}>
              {criticalDays.map((day, index) => (
                <button
                  key={`${day.date}-${day.time}`}
                  onClick={() => handleDaySelected(day.timestamp)}
                  style={{
                    background: 'rgba(20,30,45,0.7)',
                    border: `2px solid ${day.color}40`,
                    borderRadius: '12px',
                    padding: '1.2rem 0.8rem',
                    cursor: 'pointer',
                    textAlign: 'center',
                    transition: 'all 0.3s',
                    position: 'relative',
                    overflow: 'hidden'
                  }}
                  onMouseEnter={e => {
                    e.currentTarget.style.background = 'rgba(30,45,65,0.9)'
                    e.currentTarget.style.borderColor = day.color
                    e.currentTarget.style.transform = 'translateY(-4px)'
                    e.currentTarget.style.boxShadow = `0 8px 20px ${day.color}40`
                  }}
                  onMouseLeave={e => {
                    e.currentTarget.style.background = 'rgba(20,30,45,0.7)'
                    e.currentTarget.style.borderColor = `${day.color}40`
                    e.currentTarget.style.transform = 'translateY(0)'
                    e.currentTarget.style.boxShadow = 'none'
                  }}
                >
                  {/* Risk badge */}
                  <div style={{
                    position: 'absolute',
                    top: '8px',
                    right: '8px',
                    background: day.color,
                    color: '#fff',
                    padding: '3px 8px',
                    borderRadius: '6px',
                    fontFamily: bebas,
                    fontSize: '0.65rem',
                    letterSpacing: '0.08em'
                  }}>
                    {day.category}
                  </div>

                  {/* Tarih */}
                  <div style={{
                    fontFamily: bebas,
                    fontSize: '1.1rem',
                    color: 'rgba(200,235,255,0.95)',
                    marginBottom: '0.8rem',
                    letterSpacing: '0.05em'
                  }}>
                    {day.date.split('-')[2]} {['OCA', 'ŞUB', 'MAR', 'NİS', 'MAY', 'HAZ', 'TEM', 'AĞU', 'EYL', 'EKİ', 'KAS', 'ARA'][parseInt(day.date.split('-')[1]) - 1]}
                  </div>

                  {/* Risk skoru - büyük */}
                  <div style={{
                    fontFamily: bebas,
                    fontSize: '2rem',
                    color: day.color,
                    lineHeight: '1',
                    marginBottom: '0.5rem',
                    textShadow: `0 0 20px ${day.color}60`
                  }}>
                    {day.risk_score}
                  </div>
                  <div style={{
                    fontFamily: mono,
                    fontSize: '0.6rem',
                    color: 'rgba(160,200,230,0.5)',
                    letterSpacing: '0.1em'
                  }}>
                    / 100
                  </div>

                  {/* S/M skorları - küçük */}
                  <div style={{
                    display: 'flex',
                    justifyContent: 'center',
                    gap: '1rem',
                    marginTop: '0.8rem',
                    paddingTop: '0.8rem',
                    borderTop: '1px solid rgba(100,180,220,0.1)'
                  }}>
                    <div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.55rem',
                        color: 'rgba(120,160,200,0.4)',
                        marginBottom: '2px'
                      }}>S</div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.7rem',
                        color: 'rgba(100,180,255,0.8)'
                      }}>
                        {day.S_score.toFixed(2)}
                      </div>
                    </div>
                    <div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.55rem',
                        color: 'rgba(120,160,200,0.4)',
                        marginBottom: '2px'
                      }}>M</div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.7rem',
                        color: 'rgba(34,211,238,0.8)'
                      }}>
                        {day.M_score.toFixed(2)}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>

      {/* Footer */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        paddingTop: '1.5rem',
        borderTop: '1px solid rgba(100,180,220,0.08)'
      }}>
        <div style={{
          fontFamily: mono,
          fontSize: '0.6rem',
          color: 'rgba(120,160,200,0.4)',
          letterSpacing: '0.08em'
        }}>
          {criticalDays.length} KRİTİK GÜN BULUNDU
        </div>
        <button
          onClick={() => setShowDaySelector(false)}
          style={{
            background: 'rgba(100,180,220,0.06)',
            border: '1px solid rgba(100,180,220,0.15)',
            borderRadius: '8px',
            padding: '8px 20px',
            cursor: 'pointer',
            fontFamily: bebas,
            fontSize: '0.85rem',
            letterSpacing: '0.15em',
            color: 'rgba(160,210,235,0.7)',
            transition: 'all 0.25s'
          }}
          onMouseEnter={e => {
            e.currentTarget.style.background = 'rgba(100,180,220,0.12)'
            e.currentTarget.style.borderColor = 'rgba(100,180,220,0.3)'
          }}
          onMouseLeave={e => {
            e.currentTarget.style.background = 'rgba(100,180,220,0.06)'
            e.currentTarget.style.borderColor = 'rgba(100,180,220,0.15)'
          }}
        >
          İPTAL
        </button>
      </div>
    </div>
  </div>
)}



      </main>

      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Share+Tech+Mono&display=swap');
        @keyframes spin { to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}

export default function RiskCalculationPage() {
  return (
    <Suspense fallback={
      <div style={{ minHeight: '100vh', background: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: '0.85rem', letterSpacing: '0.25em', color: 'rgba(120,160,200,0.5)' }}>YÜKLENİYOR...</p>
      </div>
    }>
      <RiskCalculationContent />
    </Suspense>
  )
}
