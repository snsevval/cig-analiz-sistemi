'use client'

import PageLoading from '@/components/PageLoading'
import { API_URL } from '@/lib/config'
import { Suspense, useEffect, useState, useRef, type CSSProperties } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { ArrowLeft, MapPin, FileText, Loader2, RotateCcw } from 'lucide-react'
import RiskCharts from '@/components/RiskCharts'
import { PageHeader } from '@/components/theme/RedTheme'


// Sonuç kutusunun sağ üstündeki Simülasyon / Rapor butonları
const actionBtn = (primary: boolean): CSSProperties => ({
  display: 'inline-flex', alignItems: 'center', gap: 8,
  height: 38, padding: '0 16px', borderRadius: 0, cursor: 'pointer',
  fontSize: 14, fontWeight: 700, letterSpacing: '0.02em',
  background: primary ? '#e5232f' : '#ffffff',
  color: primary ? '#ffffff' : '#16161a',
  border: primary ? '1px solid #e5232f' : '1px solid #d4d4d8',
})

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
      ctx!.globalAlpha = opacity; ctx!.strokeStyle = 'rgba(235,235,235,1)'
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
    // Grafikler ekran görüntüsü olarak gönderilmez; backend PDF'e veriden çizer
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
      <div style={{ minHeight: '100vh', background: '#ffffff', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center', position: 'relative', zIndex: 1 }}>
          <div style={{ width: '48px', height: '48px', borderRadius: '50%', border: '2px solid transparent', borderBottomColor: 'rgba(229,35,47,0.8)', animation: 'spin 0.9s linear infinite', margin: '0 auto 1.25rem' }} />
          <p style={{ fontSize: 15, fontWeight: 600, color: 'rgba(40,40,48,0.7)' }}>Risk analizi yapılıyor…</p>
        </div>
        <style jsx global>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    )
  }

  // ── Hata ───────────────────────────────────────────────────────────────────
  if (error) {
    return (
      <div style={{ minHeight: '100vh', background: '#ffffff', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1.5rem' }}>
        <PageHeader title="Risk Hesaplama" onBack={() => router.back()} />
        <div className="app-popup popup-box" style={{ position: 'relative', zIndex: 1, background: 'rgba(239,68,68,0.07)', border: '1px solid rgba(239,68,68,0.2)', borderRadius: '12px', padding: '1.75rem', width: '100%', maxWidth: '420px' }}>
          <p style={{ fontFamily: bebas, fontSize: '0.75rem', letterSpacing: '0.2em', color: 'rgba(239,68,68,0.85)', textTransform: 'uppercase', marginBottom: '0.5rem' }}>Hata</p>
          <p style={{ fontSize: '0.75rem', color: 'rgba(228,228,228,0.8)', marginBottom: '1.25rem' }}>{error}</p>
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <button onClick={fetchRiskAnalysis} data-primary style={{ flex: 1, padding: '0.6rem', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)', borderRadius: '8px', cursor: 'pointer', color: 'rgba(239,68,68,0.85)', fontFamily: bebas, fontSize: '0.7rem', letterSpacing: '0.2em', textTransform: 'uppercase' }}>
              <RotateCcw size={11} style={{ display: 'inline', marginRight: '0.3rem' }} /> Tekrar Dene
            </button>
          </div>
        </div>
      </div>
    )
  }

  // ── Ana sayfa ───────────────────────────────────────────────────────────────
  return (
    <div className="light-page" style={{ minHeight: '100vh', background: '#ffffff', color: '#16161a', position: 'relative' }}>

      {/* ── MAIN ───────────────────────────────────────────────────────────── */}
      <main style={{ maxWidth: '1280px', margin: '0 auto', padding: '2rem 1.5rem 3rem', position: 'relative', zIndex: 1 }}>
        {riskData.length > 0 && (
          <RiskCharts
            riskData={riskData}
            slope={parseFloat(slope || '0')}
            aspectName={aspect || 'Bilinmeyen'}
            proData={proData}
            place={stationName || undefined}
            lat={lat}
            lon={lon}
            from={from}
            to={to}
            actions={
              <>
                <button onClick={handleGoToSimulation} style={actionBtn(false)}>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor"><polygon points="5,3 19,12 5,21" /></svg>
                  Simülasyon
                </button>
                <button onClick={handleGenerateReport} disabled={isReportLoading}
                  style={{ ...actionBtn(true), cursor: isReportLoading ? 'not-allowed' : 'pointer', opacity: isReportLoading ? 0.6 : 1 }}>
                  {isReportLoading
                    ? <><Loader2 size={14} style={{ animation: 'spin 0.9s linear infinite' }} /> Oluşturuluyor</>
                    : <><FileText size={14} /> Rapor</>}
                </button>
              </>
            }
          />
        )}
       {/* Kritik Gün Seçici Modal */}
      {showDaySelector && (
        <div className="app-popup" style={{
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
          <div className="popup-box" style={{
            background: 'rgba(15,20,30,0.98)',
            border: '1px solid rgba(229,35,47,0.15)',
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
                color: 'rgba(235,235,235,0.95)',
                marginBottom: '0.5rem'
              }}>
                — HANGİ GÜN İÇİN RAPOR OLUŞTURULSUN? —
              </h2>
              <p style={{
                fontFamily: mono,
                fontSize: '0.65rem',
                color: 'rgba(160,160,160,0.5)',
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
                    background: 'rgba(37,37,37,0.7)',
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
                    e.currentTarget.style.background = 'rgba(51,51,51,0.9)'
                    e.currentTarget.style.borderColor = day.color
                    e.currentTarget.style.transform = 'translateY(-4px)'
                    e.currentTarget.style.boxShadow = `0 8px 20px ${day.color}40`
                  }}
                  onMouseLeave={e => {
                    e.currentTarget.style.background = 'rgba(37,37,37,0.7)'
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
                  <div data-value style={{
                    fontFamily: bebas,
                    fontSize: '1.1rem',
                    color: 'rgba(235,235,235,0.95)',
                    marginBottom: '0.8rem',
                    letterSpacing: '0.05em'
                  }}>
                    {day.date.split('-')[2]} {['OCA', 'ŞUB', 'MAR', 'NİS', 'MAY', 'HAZ', 'TEM', 'AĞU', 'EYL', 'EKİ', 'KAS', 'ARA'][parseInt(day.date.split('-')[1]) - 1]}
                  </div>

                  {/* Risk skoru - büyük */}
                  <div data-value style={{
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
                    color: 'rgba(199,199,199,0.5)',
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
                    borderTop: '1px solid rgba(229,35,47,0.1)'
                  }}>
                    <div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.55rem',
                        color: 'rgba(160,160,160,0.4)',
                        marginBottom: '2px'
                      }}>S</div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.7rem',
                        color: 'rgba(229,35,47,0.8)'
                      }}>
                        {day.S_score.toFixed(2)}
                      </div>
                    </div>
                    <div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.55rem',
                        color: 'rgba(160,160,160,0.4)',
                        marginBottom: '2px'
                      }}>M</div>
                      <div style={{
                        fontFamily: mono,
                        fontSize: '0.7rem',
                        color: 'rgba(229,35,47,0.8)'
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
        borderTop: '1px solid rgba(229,35,47,0.08)'
      }}>
        <div style={{
          fontFamily: mono,
          fontSize: '0.6rem',
          color: 'rgba(160,160,160,0.4)',
          letterSpacing: '0.08em'
        }}>
          {criticalDays.length} KRİTİK GÜN BULUNDU
        </div>
        <button
          onClick={() => setShowDaySelector(false)}
          style={{
            background: 'rgba(229,35,47,0.06)',
            border: '1px solid rgba(229,35,47,0.15)',
            borderRadius: '8px',
            padding: '8px 20px',
            cursor: 'pointer',
            fontFamily: bebas,
            fontSize: '0.85rem',
            letterSpacing: '0.15em',
            color: 'rgba(206,206,206,0.7)',
            transition: 'all 0.25s'
          }}
          onMouseEnter={e => {
            e.currentTarget.style.background = 'rgba(229,35,47,0.12)'
            e.currentTarget.style.borderColor = 'rgba(229,35,47,0.3)'
          }}
          onMouseLeave={e => {
            e.currentTarget.style.background = 'rgba(229,35,47,0.06)'
            e.currentTarget.style.borderColor = 'rgba(229,35,47,0.15)'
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
    <Suspense fallback={<PageLoading />}>
      <RiskCalculationContent />
    </Suspense>
  )
}
