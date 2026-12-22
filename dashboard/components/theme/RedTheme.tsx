'use client'

// Beyaz zemin, siyah üst bar, kırmızı vurgu: Snowpack ve Hava Durumu sayfalarının ortak parçaları
import type { CSSProperties, ReactNode } from 'react'
import { ArrowLeft, MapPin } from 'lucide-react'

// Sayfa içeriği (beyaz zemin)
export const RED = {
  bg: '#ffffff',
  panel: '#ffffff',
  border: 'rgba(17, 17, 20, 0.12)',
  borderStrong: 'rgba(17, 17, 20, 0.22)',
  red: '#e5232f',
  redSoft: 'rgba(229, 35, 47, 0.08)',
  redGlow: '0 0 18px rgba(229, 35, 47, 0.35)',
  text: '#16161a',
  dim: 'rgba(40, 40, 48, 0.72)',
  faint: 'rgba(60, 60, 70, 0.45)',
}

// Üst bar (siyah)
const BAR = {
  text: 'rgba(245, 245, 247, 0.96)',
  dim: 'rgba(200, 200, 208, 0.72)',
  border: 'rgba(255, 255, 255, 0.10)',
  borderStrong: 'rgba(255, 255, 255, 0.18)',
}

export const bebas = "'Bebas Neue', Impact, 'Arial Narrow', sans-serif"
export const sans = "'Inter', 'Segoe UI', system-ui, sans-serif"

/** Bebas Neue yazı tipini yükler; sayfada bir kez kullanılır */
export function RedThemeStyles() {
  return (
    <style>{`
      @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&display=swap');
      @keyframes red-pulse { 0%, 100% { opacity: 1 } 50% { opacity: 0.35 } }
      @keyframes red-spin { to { transform: rotate(360deg) } }
      @keyframes red-pop { from { transform: scale(0.4); opacity: 0 } to { transform: scale(1); opacity: 1 } }
    `}</style>
  )
}

/** Karlı dağ silüeti (başlık süsü) */
export function MountainArt({ width = 760, style }: { width?: number; style?: CSSProperties }) {
  return (
    <svg width={width} viewBox="0 0 760 170" style={{ display: 'block', ...style }} aria-hidden="true">
      <defs>
        <linearGradient id="mt-rock" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#5d5d66" />
          <stop offset="0.45" stopColor="#9a9aa3" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="mt-back" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#b4b4bc" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="mt-snow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#e4e4e9" />
        </linearGradient>
      </defs>
      {/* arka sıradağ */}
      <path d="M0 150 L70 118 L120 128 L190 86 L240 104 L300 70 L350 92 L420 58 L470 84 L530 66 L590 96 L650 80 L700 104 L760 96 L760 170 L0 170 Z" fill="url(#mt-back)" opacity="0.7" />
      {/* ön dağlar */}
      <path d="M40 170 L150 120 L210 132 L300 72 L340 92 L380 30 L430 78 L470 64 L540 110 L590 96 L680 140 L740 170 Z" fill="url(#mt-rock)" />
      {/* kar örtüsü ve sırtlar */}
      <path d="M380 30 L398 52 L386 50 L392 66 L374 54 L362 62 L366 46 Z" fill="url(#mt-snow)" />
      <path d="M300 72 L314 86 L302 84 L306 96 L292 86 L284 90 Z" fill="url(#mt-snow)" opacity="0.9" />
      <path d="M470 64 L484 76 L474 76 L478 88 L464 78 L458 82 Z" fill="url(#mt-snow)" opacity="0.85" />
      <path d="M380 30 L360 70 L340 92 M380 30 L404 70 L430 78 M300 72 L282 110 M470 64 L492 104" stroke="#ffffff" strokeOpacity="0.35" strokeWidth="1.2" fill="none" />
    </svg>
  )
}

/** Sayfa köşelerindeki kırmızı ışık çizgileri */
export function RedSwooshes() {
  return (
    <svg viewBox="0 0 1600 900" preserveAspectRatio="none" aria-hidden="true"
      style={{ position: 'fixed', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 0 }}>
      <defs>
        <linearGradient id="sw-r" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#e5232f" stopOpacity="0" />
          <stop offset="0.6" stopColor="#e5232f" stopOpacity="0.55" />
          <stop offset="1" stopColor="#e5232f" stopOpacity="0.9" />
        </linearGradient>
        <filter id="sw-glow"><feGaussianBlur stdDeviation="3" /></filter>
      </defs>
      <path d="M880 230 C 1150 200, 1380 150, 1600 40" stroke="url(#sw-r)" strokeWidth="3" fill="none" filter="url(#sw-glow)" />
      <path d="M980 250 C 1220 220, 1430 180, 1600 110" stroke="url(#sw-r)" strokeWidth="1.2" fill="none" opacity="0.7" />
      <path d="M0 860 C 350 820, 700 870, 1100 900" stroke="url(#sw-r)" strokeWidth="2.5" fill="none" filter="url(#sw-glow)" opacity="0.6" />
      <path d="M1250 900 C 1380 820, 1500 780, 1600 700" stroke="url(#sw-r)" strokeWidth="2.5" fill="none" filter="url(#sw-glow)" />
    </svg>
  )
}

export const BAR_HEIGHT = 72

/** Bar içindeki dikey ayraç */
export const BarDivider = () => <div style={{ width: 1, height: 22, background: BAR.borderStrong, flexShrink: 0 }} />

/** Bar içi yazı stilleri */
export const barStyle = {
  strong: { fontSize: 16, fontWeight: 700, color: BAR.text, whiteSpace: 'nowrap' } as CSSProperties,
  text: { fontSize: 14, fontWeight: 500, color: BAR.dim, whiteSpace: 'nowrap' } as CSSProperties,
  /** Bar içindeki eylem düğmesi (ör. Simülasyon, Rapor) */
  button: {
    display: 'flex', alignItems: 'center', gap: 7, padding: '8px 14px', borderRadius: 8, cursor: 'pointer',
    background: 'rgba(229,35,47,0.12)', border: '1px solid rgba(229,35,47,0.55)', color: '#ff5a64',
    fontSize: 14, fontWeight: 700, letterSpacing: '0.04em', whiteSpace: 'nowrap',
  } as CSSProperties,
}

/** Bütün sayfaların üst barı: tavana yapışık, siyah. Sağda konum bilgisi, adım rozeti ya da sayfaya özgü içerik */
export function PageHeader({ title, subtitle, onBack, place, slope, aspect, step, right }: {
  title: string
  subtitle?: string
  onBack?: () => void
  place?: string
  slope?: string
  aspect?: string
  step?: string
  right?: ReactNode
}) {
  const info: ReactNode[] = []
  if (place) info.push(
    <div key="p" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
      <MapPin size={17} style={{ color: RED.red }} />
      <span style={barStyle.strong}>{place}</span>
    </div>
  )
  if (slope) info.push(<span key="s" style={barStyle.text}>{slope}</span>)
  if (aspect) info.push(<span key="a" style={barStyle.text}>{aspect}</span>)

  return (
    <header className="app-bar" style={{
      position: 'fixed', top: 0, left: 0, right: 0, zIndex: 1100, height: BAR_HEIGHT, padding: '0 28px',
      background: '#0a0a0c', borderBottom: `1px solid ${BAR.border}`, boxShadow: '0 4px 18px rgba(0,0,0,0.35)',
      display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 20, fontFamily: sans,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, minWidth: 0 }}>
        {onBack && (
          <button type="button" onClick={onBack} aria-label="Geri" title="Geri" style={{
            display: 'flex', alignItems: 'center', background: 'none', border: 'none', padding: 4,
            cursor: 'pointer', color: BAR.text,
          }}
            onMouseEnter={e => { e.currentTarget.style.color = RED.red }}
            onMouseLeave={e => { e.currentTarget.style.color = BAR.text }}>
            <ArrowLeft size={26} strokeWidth={2.4} />
          </button>
        )}
        <svg width="38" height="27" viewBox="0 0 80 60" fill="none" style={{ flexShrink: 0 }} aria-hidden="true">
          <polyline points="4,48 28,8 44,32" stroke={RED.red} strokeWidth="3" strokeLinejoin="round" />
          <polyline points="44,32 58,14 76,48" stroke="rgba(245,245,247,0.9)" strokeWidth="3" strokeLinejoin="round" />
        </svg>
        <div style={{ minWidth: 0 }}>
          <p style={{ fontSize: 20, fontWeight: 800, letterSpacing: '0.08em', textTransform: 'uppercase', color: BAR.text, lineHeight: 1.1, margin: 0, whiteSpace: 'nowrap' }}>{title}</p>
          {subtitle && <p style={{ fontSize: 13, fontWeight: 500, color: BAR.dim, margin: '4px 0 0', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{subtitle}</p>}
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
        {info.flatMap((el, i) => (i ? [<BarDivider key={`d${i}`} />, el] : [el]))}
        {step && (
          <>
            {info.length > 0 && <BarDivider />}
            <div style={{
              display: 'flex', alignItems: 'center', gap: 8, padding: '7px 14px', borderRadius: 8,
              border: `1px solid ${RED.red}`, background: 'rgba(229,35,47,0.12)',
            }}>
              <span style={{ width: 7, height: 7, borderRadius: '50%', background: RED.red, animation: 'red-pulse 2s infinite' }} />
              <span style={{ fontSize: 14, fontWeight: 800, letterSpacing: '0.08em', color: '#ff5a64', whiteSpace: 'nowrap' }}>{step}</span>
            </div>
          </>
        )}
        {right && (
          <>
            {(info.length > 0 || step) && <BarDivider />}
            {right}
          </>
        )}
      </div>
    </header>
  )
}

/** Panel kartı */
export const panelStyle: CSSProperties = {
  background: RED.panel,
  border: `1px solid ${RED.border}`,
  borderRadius: 16,
  boxShadow: '0 10px 40px rgba(0,0,0,0.5)',
}
