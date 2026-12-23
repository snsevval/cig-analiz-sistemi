'use client'

import React, { useState, useEffect } from 'react'
import dynamic from 'next/dynamic'
import { useRouter } from 'next/navigation'
import { MapPin, Calendar, Search, X, Satellite, Cloud } from 'lucide-react'
import DatePicker from 'react-datepicker'
import 'react-datepicker/dist/react-datepicker.css'
import type { Station } from '@/components/AnalyticsMap'
import { PageHeader, BarDivider, barStyle } from '@/components/theme/RedTheme'

const MapComponent = dynamic(() => import('@/components/AnalyticsMap'), { ssr: false })

// Takvimden gelen tarih yerel gece yarısıdır; toISOString UTC'ye çevirip Türkiye'de bir gün geri kaydırır
const localDay = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

const STATIONS: Station[] = [
  { id: '1', name: 'Gebze',                lat: 40.79, lon: 29.45, elevation: 90   },
  { id: '2', name: 'Atatürk Üniversitesi', lat: 39.25, lon: 41.24, elevation: 1650 },
  { id: '3', name: 'İzmir - Bozdağ',       lat: 38.63, lon: 28.13, elevation: 1993 },
  { id: '4', name: 'Kocaeli - Kartepe',    lat: 40.43, lon: 29.84, elevation: 1964 },
  { id: '5', name: 'Bitlis - Dideban',     lat: 38.4030, lon: 42.1211, elevation: 1743 },
  { id: '6', name: 'Van - Bahçesaray',     lat: 38.1266, lon: 42.8059, elevation: 1631 },
]

const C = {
  bg:        'rgba(4, 6, 12, 0.94)',
  border:    'rgba(197,197,197,0.08)',
  borderHov: 'rgba(197,197,197,0.22)',
  text:      'rgba(225,225,225,0.92)',
  textDim:   'rgba(255, 255, 255, 0.62)',
  textFaint: 'rgba(188,188,188,0.7)',
  accent:    'rgba(217,217,217,0.85)',
  accentDim: 'rgba(255, 255, 255, 0.45)',
  itemBg:    'rgba(255,255,255,0.025)',
  btnBg:     'rgba(197,197,197,0.06)',
  btnHov:    'rgba(197,197,197,0.13)',
}

export default function AnalyticsPage() {
  const router = useRouter()
  const [selectedStation, setSelectedStation] = useState<Station>(STATIONS[0])
  const [startDate, setStartDate]   = useState<Date | null>(null)
  const [endDate, setEndDate]       = useState<Date | null>(null)
  const [useExternalAPI, setUseExternalAPI] = useState(false)
  const [showAPIModal, setShowAPIModal]     = useState(false)
  const [apiLatitude, setApiLatitude]   = useState('')
  const [apiLongitude, setApiLongitude] = useState('')
  const [isLoadingAPI, setIsLoadingAPI] = useState(false)
  const [apiError, setApiError]         = useState('')

  useEffect(() => {
    const end = new Date(), start = new Date()
    start.setDate(start.getDate() - 7)
    setStartDate(start); setEndDate(end)
  }, [])

  const handleQuickSelect = (days: number) => {
    const end = new Date(), start = new Date()
    start.setDate(start.getDate() - days)
    setStartDate(start); setEndDate(end)
  }

  const handleAnalyze = () => {
    if (useExternalAPI) setShowAPIModal(true)
    else navigateToRiskAnalysis()
  }

  const navigateToRiskAnalysis = () => {
    if (!startDate || !endDate) return
    const lat       = useExternalAPI ? parseFloat(apiLatitude)  : selectedStation.lat
    const lon       = useExternalAPI ? parseFloat(apiLongitude) : selectedStation.lon
    const elevation = useExternalAPI ? 0 : selectedStation.elevation
    const params = new URLSearchParams({
      station:        useExternalAPI ? 'external' : selectedStation.id,
      stationName:    useExternalAPI ? `Özel Konum (${apiLatitude}, ${apiLongitude})` : selectedStation.name,
      lat:            lat.toString(),
      lon:            lon.toString(),
      elevation:      elevation.toString(),
      from:           localDay(startDate),
      to:             localDay(endDate),
      useExternalAPI: useExternalAPI.toString(),
    })
    router.push(`/analytics/risk-scanner?${params.toString()}`)
  }

  const fetchOpenMeteoData = async () => {
    if (!apiLatitude || !apiLongitude || !startDate || !endDate) { setApiError('Lütfen tüm alanları doldurun'); return }
    setIsLoadingAPI(true); setApiError('')
    try {
      const lat = parseFloat(apiLatitude), lon = parseFloat(apiLongitude)
      if (isNaN(lat) || isNaN(lon)) { setApiError('Geçersiz koordinatlar'); setIsLoadingAPI(false); return }
      sessionStorage.setItem('externalAPIData', JSON.stringify({
        source: 'open-meteo', latitude: lat, longitude: lon,
        locationName: `Özel Konum (${lat.toFixed(4)}, ${lon.toFixed(4)})`,
      }))
      setShowAPIModal(false); navigateToRiskAnalysis()
    } catch (error) {
      console.error('Hata:', error); setApiError('Koordinatlar kaydedilemedi.')
    } finally { setIsLoadingAPI(false) }
  }

  const isDateValid = startDate && endDate && startDate <= endDate

  const mono  = "'Share Tech Mono', 'Courier New', monospace"
  const bebas = "'Bebas Neue', 'Impact', sans-serif"

  const card: React.CSSProperties = {
    background: C.bg,
    border: `1px solid ${C.border}`,
    borderRadius: '8px',
    padding: '0.9rem 1rem',
    backdropFilter: 'blur(28px)',
    WebkitBackdropFilter: 'blur(28px)',
  }

  const secHead:  React.CSSProperties = { display:'flex', alignItems:'center', gap:'0.4rem', marginBottom:'0.65rem' }
  const secTitle: React.CSSProperties = { fontSize:12, fontWeight:600, letterSpacing:'0.06em', color: C.textDim, textTransform:'uppercase' as const }
  const lbig:     React.CSSProperties = { fontSize:15, fontWeight:600, color: C.text }
  const lsmall:   React.CSSProperties = { fontSize:11, fontWeight:600, letterSpacing:'0.05em', color: C.textDim, textTransform:'uppercase' as const }

  return (
    <div style={{ minHeight:'100vh', display:'flex', flexDirection:'column', background:'#000', color: C.text, fontFamily: mono, position: 'relative' }}>

      {/* ── API MODAL ── */}
      {showAPIModal && (
        <div className="app-popup" style={{ position:'fixed', inset:0, zIndex:2000, display:'flex', alignItems:'center', justifyContent:'center' }}>
          <div style={{ position:'absolute', inset:0, backdropFilter:'blur(16px)', WebkitBackdropFilter:'blur(16px)', background:'rgba(0,0,0,0.82)' }} onClick={() => setShowAPIModal(false)}/>
          <div className="popup-box" style={{
            position:'relative', width:'440px',
            background:'rgba(4,6,14,0.98)',
            border:`1px solid ${C.border}`,
            borderRadius:'10px', padding:'1.5rem',
            boxShadow:'0 0 60px rgba(0,0,0,0.95)',
          }}>
            <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:'0.6rem' }}>
              <span />
              <button onClick={() => setShowAPIModal(false)} style={{ background:'none', border:`1px solid ${C.border}`, borderRadius:'5px', padding:'4px', cursor:'pointer', display:'flex', alignItems:'center' }}>
                <X size={15} style={{ color: C.textDim }}/>
              </button>
            </div>

            <div style={{ display:'flex', flexDirection:'column', gap:'0.7rem', marginBottom:'1.2rem' }}>
              {[
                { label:'ENLEM (°K)',  val:apiLatitude,  set:setApiLatitude,  ph:'örn. 40.7969' },
                { label:'BOYLAM (°D)', val:apiLongitude, set:setApiLongitude, ph:'örn. 29.4500'  },
              ].map(({ label, val, set, ph }) => (
                <div key={label}>
                  <p style={{ ...lsmall, marginBottom:'0.35rem' }}>{label}</p>
                  <input type="text" step="0.0001" value={val} onChange={e => set(e.target.value)} placeholder={ph}
                    style={{ width:'100%', padding:'0.5rem 0.75rem', background:'rgba(255,255,255,0.03)', border:`1px solid ${C.border}`, borderRadius:'5px', outline:'none', color: C.text, fontSize:'0.72rem', fontFamily: mono }}/>
                </div>
              ))}
            </div>

            {apiError && (
              <div style={{ marginBottom:'1rem', padding:'0.5rem 0.75rem', background:'rgba(200,80,80,0.07)', border:'1px solid rgba(200,80,80,0.18)', borderRadius:'5px' }}>
                <p style={{ fontFamily: mono, fontSize:'0.6rem', color:'rgba(220,100,100,0.85)' }}>{apiError}</p>
              </div>
            )}

            <div style={{ display:'flex', gap:'0.7rem' }}>
              <button onClick={() => setShowAPIModal(false)} style={{ flex:1, padding:'0.65rem', background: C.btnBg, border:`1px solid ${C.border}`, borderRadius:'7px', cursor:'pointer', color: C.textDim, fontFamily: bebas, fontSize:'0.85rem', letterSpacing:'0.2em', transition:'all 0.2s' }}
                onMouseEnter={e=>{e.currentTarget.style.background=C.btnHov;e.currentTarget.style.color=C.text}}
                onMouseLeave={e=>{e.currentTarget.style.background=C.btnBg;e.currentTarget.style.color=C.textDim}}
              >İPTAL</button>
              <button onClick={fetchOpenMeteoData} data-primary disabled={isLoadingAPI} style={{ flex:1, padding:'0.65rem', background: isLoadingAPI ? C.btnBg : 'rgba(197,197,197,0.1)', border:`1px solid ${C.borderHov}`, borderRadius:'7px', cursor: isLoadingAPI ? 'not-allowed':'pointer', color: C.text, fontFamily: bebas, fontSize:'0.85rem', letterSpacing:'0.2em', transition:'all 0.2s' }}>
                {isLoadingAPI ? 'YÜKLENİYOR...' : 'DEVAM ET'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── MAIN ── */}
      <div style={{ flex:1, display:'flex', overflow:'hidden', position:'relative', minHeight: '100vh' }}>

        {/* Harita — tam ekran */}
        <div style={{ flex:'0 0 100%', position:'relative' }} suppressHydrationWarning>
          <MapComponent stations={STATIONS} selectedStation={selectedStation} onSelectStation={setSelectedStation}/>
        </div>

        {/* ── SAĞ PANEL ── */}
        <div style={{
          position:'absolute', top:'1rem', right:'1rem',
          width:'330px', maxHeight:'calc(100vh - 2rem)',
          overflowY:'auto', zIndex:900,
          display:'flex', flexDirection:'column', gap:'0.65rem',
        }}>

          {/* Harici API toggle */}
          <div style={card}>
            <label style={{ display:'flex', alignItems:'center', justifyContent:'space-between', cursor:'pointer' }}>
              <div style={{ display:'flex', alignItems:'center', gap:'0.7rem' }}>
                <div style={{ width:'34px', height:'34px', borderRadius:'7px', background:'rgba(197,197,197,0.05)', border:`1px solid ${C.border}`, display:'flex', alignItems:'center', justifyContent:'center' }}>
                  <Satellite size={15} style={{ color: C.accentDim }}/>
                </div>
                <div>
                  <p style={lbig}>Harici API</p>
                  <p style={lsmall}>Özel konum verisi çek</p>
                </div>
              </div>
              <div style={{ position:'relative', width:'42px', height:'22px' }}>
                <input type="checkbox" checked={useExternalAPI} onChange={e => setUseExternalAPI(e.target.checked)} style={{ opacity:0, position:'absolute', inset:0, cursor:'pointer', zIndex:2 }}/>
                <div style={{ position:'absolute', inset:0, borderRadius:'999px', background: useExternalAPI ? 'rgba(217,217,217,0.25)' : 'rgba(255,255,255,0.04)', border:`1px solid ${useExternalAPI ? C.accentDim : C.border}`, transition:'all 0.3s' }}/>
                <div style={{ position:'absolute', top:'3px', left: useExternalAPI ? '22px':'3px', width:'14px', height:'14px', borderRadius:'50%', background: useExternalAPI ? C.accent : 'rgba(167,167,167,0.35)', transition:'all 0.3s' }}/>
              </div>
            </label>
          </div>

          {/* İstasyon bilgisi */}
          {!useExternalAPI && (
            <div style={card}>
              <div style={secHead}>
                <MapPin size={12} style={{ color: C.accentDim }}/>
                <span style={secTitle}>Seçili İstasyon</span>
              </div>
              <p style={{ fontSize:20, fontWeight:700, color: C.text, marginBottom:'0.7rem' }}>
                {selectedStation.name}
              </p>
              <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:'0.45rem' }}>
                {[
                  { label:'ENLEM',      val:`${selectedStation.lat.toFixed(4)}°K` },
                  { label:'BOYLAM',     val:`${selectedStation.lon.toFixed(4)}°D` },
                  { label:'YÜKSEKLİK', val:`${selectedStation.elevation} m`      },
                  { label:'SAAT DİLİMİ',val:'UTC+3'                              },
                ].map(({ label, val }) => (
                  <div key={label} style={{ padding:'0.45rem 0.55rem', background: C.itemBg, borderRadius:'5px', border:`1px solid ${C.border}` }}>
                    <p style={lsmall}>{label}</p>
                    <p style={{ fontSize:14, fontWeight:500, color: C.text, marginTop:'2px' }}>{val}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tarih aralığı */}
          <div style={card}>
            <div style={secHead}>
              <Calendar size={12} style={{ color: C.accentDim }}/>
              <span style={secTitle}>Tarih Aralığı</span>
            </div>

            <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:'0.45rem', marginBottom:'0.7rem' }}>
              {[
                { label:'BAŞLANGIÇ', date:startDate, onChange:setStartDate },
                { label:'BİTİŞ',    date:endDate,   onChange:setEndDate   },
              ].map(({ label, date, onChange }) => (
                <div key={label}>
                  <p style={{ ...lsmall, marginBottom:'0.28rem' }}>{label}</p>
                  <DatePicker selected={date} onChange={onChange} startDate={startDate} endDate={endDate}
                    minDate={label==='BİTİŞ' ? startDate ?? undefined : undefined}
                    dateFormat="dd.MM.yyyy" placeholderText="Seç" className="datepicker-dark"
                    portalId="datepicker-portal" popperPlacement={label==='BİTİŞ' ? 'bottom-end' : 'bottom-start'}/>
                </div>
              ))}
            </div>

            <p style={{ ...lsmall, marginBottom:'0.35rem' }}>Hızlı Seçim</p>
            <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr 1fr', gap:'0.35rem', marginBottom:'0.7rem' }}>
              {[7, 30, 90].map(d => (
                <button key={d} onClick={() => handleQuickSelect(d)} style={{
                  padding:'0.42rem 0',
                  background: C.btnBg,
                  border:`1px solid ${C.border}`,
                  borderRadius:'5px', cursor:'pointer',
                  color: C.textDim,
                  fontSize:13, fontWeight:600, letterSpacing:'0.04em',
                  transition:'all 0.2s',
                }}
                  onMouseEnter={e=>{e.currentTarget.style.background=C.btnHov;e.currentTarget.style.borderColor=C.borderHov;e.currentTarget.style.color=C.text}}
                  onMouseLeave={e=>{e.currentTarget.style.background=C.btnBg;e.currentTarget.style.borderColor=C.border;e.currentTarget.style.color=C.textDim}}
                >
                  {d} GÜN
                </button>
              ))}
            </div>

            {isDateValid && (
              <div style={{ padding:'0.55rem 0.7rem', background: C.itemBg, border:`1px solid ${C.border}`, borderRadius:'5px' }}>
                <p style={{ ...lsmall, marginBottom:'0.22rem' }}>Seçilen Dönem</p>
                <p style={{ fontSize:14, fontWeight:500, color: C.text }}>
                  {startDate!.toLocaleDateString('tr-TR')} – {endDate!.toLocaleDateString('tr-TR')}
                </p>
                <p style={{ fontSize:12, color: C.textDim, marginTop:'2px' }}>
                  {Math.ceil((endDate!.getTime()-startDate!.getTime())/(1000*60*60*24))} gün
                </p>
              </div>
            )}
          </div>

          {/* ANALİZ BUTONU */}
          {isDateValid && (
            <button onClick={handleAnalyze} style={{
              width:'100%', padding:'0.95rem',
              background:'rgba(236,239,243,0.96)',
              border:`1px solid ${C.borderHov}`,
              borderRadius:'8px', cursor:'pointer',
              backdropFilter:'blur(28px)', WebkitBackdropFilter:'blur(28px)',
              transition:'all 0.25s',
            }}
              onMouseEnter={e=>{e.currentTarget.style.background='#ffffff';e.currentTarget.style.borderColor='rgba(217,217,217,0.4)';e.currentTarget.style.boxShadow='0 0 20px rgba(0,0,0,0.4)'}}
              onMouseLeave={e=>{e.currentTarget.style.background='rgba(236,239,243,0.96)';e.currentTarget.style.borderColor=C.borderHov;e.currentTarget.style.boxShadow='none'}}
            >
              <div style={{ display:'flex', alignItems:'center', justifyContent:'center', gap:'0.55rem', marginBottom:'0.18rem' }}>
                <Search size={15} style={{ color: '#0a0a0a' }}/>
                <span style={{ fontSize:15, fontWeight:700, letterSpacing:'0.08em', color: '#0a0a0a' }}>
                  ANALİZİ BAŞLAT
                </span>
              </div>
              <p style={{ fontSize:12, fontWeight:500, letterSpacing:'0.02em', color: 'rgba(10,10,10,0.65)' }}>
                Risk tarama noktasını seç
              </p>
            </button>
          )}

        </div>
      </div>

      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Share+Tech+Mono&display=swap');

        @keyframes pulse-dot {
          0%,100%{opacity:1;transform:scale(1)}
          50%{opacity:.35;transform:scale(.65)}
        }

        .datepicker-dark {
          width: 100%;
          padding: 0.42rem 0.55rem;
          background: rgba(255,255,255,0.03);
          border: 1px solid rgba(197,197,197,0.08);
          border-radius: 5px;
          color: rgba(225,225,225,0.9);
          font-size: 14px;
          font-family: 'Share Tech Mono','Courier New',monospace;
          outline: none;
          cursor: pointer;
        }
        .datepicker-dark:focus { border-color: rgba(197,197,197,0.3); }

        .react-datepicker-popper { z-index: 9999 !important; }
        .react-datepicker {
          background: rgba(4,6,14,0.97) !important;
          border: 1px solid rgba(197,197,197,0.1) !important;
          font-family: 'Share Tech Mono','Courier New',monospace !important;
          font-size: 0.65rem !important;
          backdrop-filter: blur(30px) !important;
          -webkit-backdrop-filter: blur(30px) !important;
          box-shadow: 0 8px 40px rgba(0,0,0,0.9) !important;
        }
        .react-datepicker__header {
          background: rgba(4,6,14,0.99) !important;
          border-bottom: 1px solid rgba(197,197,197,0.07) !important;
        }
        .react-datepicker__current-month,
        .react-datepicker__day-name { color: rgba(178,178,178,0.6) !important; font-family: 'Share Tech Mono','Courier New',monospace !important; letter-spacing: 0.06em; }
        .react-datepicker__day { color: rgba(255,255,255,0.75) !important; border-radius: 4px !important; }
        .react-datepicker__day:hover { background: rgba(197,197,197,0.1) !important; }
        .react-datepicker__day--selected,
        .react-datepicker__day--range-start,
        .react-datepicker__day--range-end { background: rgba(197,197,197,0.2) !important; color: rgba(235,235,235,0.98) !important; }
        .react-datepicker__day--in-range { background: rgba(197,197,197,0.08) !important; color: rgba(217,217,217,0.85) !important; }
        .react-datepicker__day--keyboard-selected { background: rgba(197,197,197,0.1) !important; }
        .react-datepicker__day--disabled { color: rgba(128,128,128,0.25) !important; }
        .react-datepicker__navigation-icon::before { border-color: rgba(178,178,178,0.45) !important; }
        .react-datepicker__triangle { display: none !important; }
      `}</style>
    </div>
  )
}
