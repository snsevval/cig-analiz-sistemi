'use client'

import { API_URL } from '@/lib/config'
import { Download, ExternalLink } from 'lucide-react'

interface NivizInlinePanelProps {
  simulationId: string
  screenshotUrl: string
}

const mono = "'Courier New', monospace"

export function NivizInlinePanel({ simulationId, screenshotUrl }: NivizInlinePanelProps) {
  const proUrl = `${API_URL}/api/snowpack/pro/${simulationId}`

  const handleDownloadPro = async () => {
    try {
      const response = await fetch(proUrl)
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = `snowpack_${simulationId}.pro`
      document.body.appendChild(a); a.click()
      document.body.removeChild(a); window.URL.revokeObjectURL(url)
    } catch { alert('İndirme başarısız. Lütfen tekrar deneyin.') }
  }

  const handleDownloadScreenshot = async () => {
    try {
      const response = await fetch(screenshotUrl)
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = `niviz_${simulationId}.png`
      document.body.appendChild(a); a.click()
      document.body.removeChild(a); window.URL.revokeObjectURL(url)
    } catch { alert('İndirme başarısız. Lütfen tekrar deneyin.') }
  }

  const handleOpenNiviz = () => {
    const message =
      "NIViz'e yönlendirileceksiniz.\n\n" +
      ".pro dosyasını yüklemek için:\n" +
      "1. Dosya menüsüne tıklayın\n" +
      "2. 'Open Profile' seçeneğini seçin\n" +
      "3. .pro dosyasını seçin\n\n" +
      "Devam etmek istiyor musunuz?"
    if (confirm(message)) window.open('https://run.niviz.org', '_blank')
  }

  return (
    <div style={{
      marginTop: '1rem', borderRadius: '10px',
      border: '1px solid rgba(100,180,220,0.1)',
      background: 'rgba(0,0,0,0.5)', overflow: 'hidden',
      fontFamily: mono,
    }}>

      {/* Header */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: '0.75rem',
        padding: '0.85rem 1.25rem',
        borderBottom: '1px solid rgba(100,180,220,0.08)',
        background: 'rgba(0,0,0,0.4)',
      }}>
        <div style={{
          width: '34px', height: '34px', borderRadius: '8px', flexShrink: 0,
          background: 'rgba(0,229,255,0.08)', border: '1px solid rgba(0,229,255,0.2)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: '0.8rem', fontWeight: 700, color: 'rgba(0,229,255,0.85)',
        }}>N</div>
        <div>
          <p style={{ fontSize: '0.85rem', fontWeight: 700, color: 'rgba(200,225,245,0.85)', letterSpacing: '0.06em' }}>NIViz Önizleme</p>
          <p style={{ fontSize: '0.7rem', color: 'rgba(120,160,200,0.55)', letterSpacing: '0.04em', marginTop: '2px' }}>Statik kar paketi profil ekran görüntüsü</p>
        </div>
      </div>

      {/* Görüntü */}
      <div style={{ padding: '1rem 1.25rem', background: 'rgba(0,0,0,0.3)', display: 'flex', justifyContent: 'center' }}>
        <img
          src={screenshotUrl}
          alt="NIViz Ekran Görüntüsü"
          style={{ maxWidth: '100%', maxHeight: '500px', objectFit: 'contain', borderRadius: '8px', boxShadow: '0 4px 24px rgba(0,0,0,0.5)' }}
        />
      </div>

      {/* Butonlar */}
      <div style={{ padding: '0.85rem 1.25rem', borderTop: '1px solid rgba(100,180,220,0.08)', background: 'rgba(0,0,0,0.35)' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: '0.5rem', marginBottom: '0.75rem' }}>

          {/* PRO İndir */}
          <button onClick={handleDownloadPro} style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
            padding: '0.55rem 0.5rem',
            background: 'rgba(0,229,255,0.06)', border: '1px solid rgba(0,229,255,0.2)',
            borderRadius: '7px', cursor: 'pointer',
            color: 'rgba(0,229,255,0.85)', fontSize: '0.7rem', letterSpacing: '0.08em', textTransform: 'uppercase',
            fontFamily: mono, transition: 'all 0.2s',
          }}
            onMouseEnter={e => { e.currentTarget.style.background = 'rgba(0,229,255,0.12)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.35)' }}
            onMouseLeave={e => { e.currentTarget.style.background = 'rgba(0,229,255,0.06)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.2)' }}
          >
            <Download size={14} /> PRO Dosyası
          </button>

          {/* Görüntü İndir */}
          <button onClick={handleDownloadScreenshot} style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
            padding: '0.65rem 0.5rem',
            background: 'rgba(167,139,250,0.06)', border: '1px solid rgba(167,139,250,0.2)',
            borderRadius: '7px', cursor: 'pointer',
            color: 'rgba(167,139,250,0.85)', fontSize: '0.7rem', letterSpacing: '0.08em', textTransform: 'uppercase',
            fontFamily: mono, transition: 'all 0.2s',
          }}
            onMouseEnter={e => { e.currentTarget.style.background = 'rgba(167,139,250,0.12)'; e.currentTarget.style.borderColor = 'rgba(167,139,250,0.35)' }}
            onMouseLeave={e => { e.currentTarget.style.background = 'rgba(167,139,250,0.06)'; e.currentTarget.style.borderColor = 'rgba(167,139,250,0.2)' }}
          >
            <Download size={14} /> Ekran Görüntüsü
          </button>

          {/* NIViz Aç */}
          <button onClick={handleOpenNiviz} style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
            padding: '0.65rem 0.5rem',
            background: 'rgba(52,211,153,0.06)', border: '1px solid rgba(52,211,153,0.2)',
            borderRadius: '7px', cursor: 'pointer',
            color: 'rgba(52,211,153,0.85)', fontSize: '0.7rem', letterSpacing: '0.08em', textTransform: 'uppercase',
            fontFamily: mono, transition: 'all 0.2s',
          }}
            onMouseEnter={e => { e.currentTarget.style.background = 'rgba(52,211,153,0.12)'; e.currentTarget.style.borderColor = 'rgba(52,211,153,0.35)' }}
            onMouseLeave={e => { e.currentTarget.style.background = 'rgba(52,211,153,0.06)'; e.currentTarget.style.borderColor = 'rgba(52,211,153,0.2)' }}
          >
            <ExternalLink size={14} /> NIViz Sitesi
          </button>
        </div>

        <p style={{ fontSize: '0.7rem', color: 'rgba(120,160,200,0.5)', textAlign: 'center', letterSpacing: '0.04em' }}>
          · PRO dosyasını indirip NIViz sitesine yükleyin — etkileşimli analiz için
        </p>
      </div>
    </div>
  )
}