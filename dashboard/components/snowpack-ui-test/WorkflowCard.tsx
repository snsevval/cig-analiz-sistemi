import {
  Play,
  Loader2,
  CheckCircle2,
  Eye,
  FileText,
  Send,
  FileCode,
  BarChart3,
  ArrowRight,
} from 'lucide-react'
import { ChevronDown, ChevronUp } from 'lucide-react'
import { NivizInlinePanel } from '@/components/ScreenshotModal'

const bebas = "'Bebas Neue', 'Courier New', monospace"
const sans  = "'Inter', 'Segoe UI', system-ui, sans-serif"

interface WorkflowCardProps {
  smetStatus: 'not-started' | 'generating' | 'ready'
  snowpackStatus: 'waiting' | 'running' | 'completed'
  nivizStatus: 'waiting' | 'ready'
  reportStatus: 'waiting' | 'generating' | 'completed'
  onGenerateSMET: () => void
  onRunSnowpack: () => void
  onOpenNiViz: () => void
  onNextToRiskScanner: () => void
  onGenerateReport: () => void
  onSendEmail: () => void
  nivizExpanded: boolean
  nivizLoading: boolean
  screenshotUrl: string
  simulationId: string | null
  onToggleNiviz: () => void
}

const cardStyle: React.CSSProperties = {
  background: 'rgba(0, 0, 0, 1)',
  backdropFilter: 'blur(24px)',
  WebkitBackdropFilter: 'blur(24px)',
  borderRadius: '16px',
  border: '1px solid rgba(255,255,255,0.07)',
  padding: '1.75rem',
  boxShadow: '0 8px 32px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.04)',
  transition: 'border-color 0.3s',
}

const btnCyan: React.CSSProperties = {
  fontFamily: bebas,
  fontSize: '1rem',
  letterSpacing: '0.18em',
  background: 'linear-gradient(135deg, rgba(0,229,255,0.15), rgba(0,191,165,0.15))',
  border: '1px solid rgba(0,229,255,0.35)',
  color: 'rgba(0,229,255,0.95)',
  boxShadow: '0 0 16px rgba(0,229,255,0.12), inset 0 1px 0 rgba(0,229,255,0.1)',
  transition: 'all 0.2s',
}

const hoverOn  = (e: React.MouseEvent<HTMLDivElement>) => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.18)' }
const hoverOff = (e: React.MouseEvent<HTMLDivElement>) => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.07)' }

export function WorkflowCard({
  smetStatus,
  snowpackStatus,
  nivizStatus,
  reportStatus,
  onGenerateSMET,
  onRunSnowpack,
  onOpenNiViz,
  onNextToRiskScanner,
  onGenerateReport,
  onSendEmail,
  nivizExpanded,
  nivizLoading,
  screenshotUrl,
  simulationId,
  onToggleNiviz,
}: WorkflowCardProps) {
  return (
    <div>
      <div className="space-y-4">

        {/* Adım 1: SMET */}
        <div style={cardStyle} onMouseEnter={hoverOn} onMouseLeave={hoverOff}>
          <div className="flex items-start justify-between mb-5">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)' }}>
                <FileCode className="w-5 h-5" style={{ color: 'rgba(220,235,248,0.7)' }} />
              </div>
              <div>
                <h3 style={{ fontFamily: bebas, fontSize: '1.45rem', letterSpacing: '0.1em', color: 'rgba(220,235,248,0.95)' }}>
                  1. SMET Dosyası Oluştur
                </h3>
                <p style={{ fontFamily: sans, fontSize: '0.95rem', color: 'rgba(160,185,210,0.6)', marginTop: '4px' }}>
                  Meteorolojik girdi dosyalarını hazırla
                </p>
              </div>
            </div>
            <StatusPill
              status={smetStatus === 'not-started' ? 'Başlamadı' : smetStatus === 'generating' ? 'Oluşturuluyor...' : 'Hazır'}
              variant={smetStatus}
            />
          </div>
          <button
            onClick={onGenerateSMET}
            disabled={smetStatus !== 'not-started'}
            className="flex items-center gap-2 px-7 py-3 rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            style={btnCyan}
            onMouseEnter={e => { if (!(e.currentTarget as HTMLButtonElement).disabled) { e.currentTarget.style.boxShadow = '0 0 28px rgba(0,229,255,0.25)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.6)' }}}
            onMouseLeave={e => { e.currentTarget.style.boxShadow = '0 0 16px rgba(0,229,255,0.12)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.35)' }}
          >
            {smetStatus === 'generating' ? <><Loader2 className="w-4 h-4 animate-spin" /> Oluşturuluyor...</>
            : smetStatus === 'ready'     ? <><CheckCircle2 className="w-4 h-4" /> SMET Hazır</>
            :                              <><Play className="w-4 h-4" /> SMET Oluştur</>}
          </button>
        </div>

        {/* Adım 2: Snowpack */}
        <div style={cardStyle} onMouseEnter={hoverOn} onMouseLeave={hoverOff}>
          <div className="flex items-start justify-between mb-5">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)' }}>
                <BarChart3 className="w-5 h-5" style={{ color: 'rgba(220,235,248,0.7)' }} />
              </div>
              <div>
                <h3 style={{ fontFamily: bebas, fontSize: '1.45rem', letterSpacing: '0.1em', color: 'rgba(220,235,248,0.95)' }}>
                  2. Snowpack Modelini Çalıştır
                </h3>
                <p style={{ fontFamily: sans, fontSize: '0.95rem', color: 'rgba(160,185,210,0.6)', marginTop: '4px' }}>
                  SMET verisiyle simülasyonu çalıştır
                </p>
              </div>
            </div>
            <StatusPill
              status={snowpackStatus === 'waiting' ? 'Bekliyor' : snowpackStatus === 'running' ? 'Çalışıyor...' : 'Tamamlandı'}
              variant={snowpackStatus}
            />
          </div>
          <button
            onClick={onRunSnowpack}
            disabled={smetStatus !== 'ready' || snowpackStatus !== 'waiting'}
            className="flex items-center gap-2 px-7 py-3 rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            style={btnCyan}
            onMouseEnter={e => { if (!(e.currentTarget as HTMLButtonElement).disabled) { e.currentTarget.style.boxShadow = '0 0 28px rgba(0,229,255,0.25)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.6)' }}}
            onMouseLeave={e => { e.currentTarget.style.boxShadow = '0 0 16px rgba(0,229,255,0.12)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.35)' }}
          >
            {snowpackStatus === 'running'   ? <><Loader2 className="w-4 h-4 animate-spin" /> Simülasyon Çalışıyor...</>
            : snowpackStatus === 'completed' ? <><CheckCircle2 className="w-4 h-4" /> Simülasyon Tamamlandı</>
            :                                  <><Play className="w-4 h-4" /> Snowpack Çalıştır</>}
          </button>
          {smetStatus !== 'ready' && (
            <p style={{ fontFamily: sans, fontSize: '0.78rem', color: 'rgba(120,150,180,0.5)', marginTop: '0.75rem' }}>
              • Önce SMET dosyasının oluşturulması gerekiyor
            </p>
          )}
        </div>

        {/* Adım 3: NiViz */}
        <div style={cardStyle} onMouseEnter={hoverOn} onMouseLeave={hoverOff}>
          <div className="flex items-start justify-between mb-5">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)' }}>
                <Eye className="w-5 h-5" style={{ color: 'rgba(220,235,248,0.7)' }} />
              </div>
              <div>
                <h3 style={{ fontFamily: bebas, fontSize: '1.45rem', letterSpacing: '0.1em', color: 'rgba(220,235,248,0.95)' }}>
                  3. NiViz ile Görselleştir
                </h3>
                <p style={{ fontFamily: sans, fontSize: '0.95rem', color: 'rgba(160,185,210,0.6)', marginTop: '4px' }}>
                  Etkileşimli kar paketi profil görüntüleyici
                </p>
              </div>
            </div>
            <StatusPill status={nivizStatus === 'waiting' ? 'Bekliyor' : 'Hazır'} variant={nivizStatus} />
          </div>
          <button
            onClick={() => {
              if (snowpackStatus !== 'completed') return
              if (!screenshotUrl) onOpenNiViz()
              else onToggleNiviz()
            }}
            disabled={snowpackStatus !== 'completed'}
            className="flex items-center gap-2 px-7 py-3 rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            style={btnCyan}
            onMouseEnter={e => { if (!(e.currentTarget as HTMLButtonElement).disabled) { e.currentTarget.style.boxShadow = '0 0 28px rgba(0,229,255,0.25)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.6)' }}}
            onMouseLeave={e => { e.currentTarget.style.boxShadow = '0 0 16px rgba(0,229,255,0.12)'; e.currentTarget.style.borderColor = 'rgba(0,229,255,0.35)' }}
          >
            {nivizLoading
              ? <><Loader2 className="w-4 h-4 animate-spin" /> Önizleme Hazırlanıyor...</>
              : <>
                  <Eye className="w-4 h-4" />
                  {screenshotUrl ? (nivizExpanded ? 'Önizlemeyi Gizle' : 'Önizlemeyi Göster') : 'Önizleme Oluştur'}
                  {screenshotUrl && (nivizExpanded ? <ChevronUp className="w-4 h-4 ml-1 opacity-90" /> : <ChevronDown className="w-4 h-4 ml-1 opacity-90" />)}
                </>
            }
          </button>
          {nivizStatus === 'ready' && (
            <div className="mt-4 flex gap-3" style={{ fontFamily: sans, fontSize: '0.76rem', color: 'rgba(120,150,180,0.5)' }}>
              <div className="flex items-center gap-1"><FileCode className="w-3 h-3" /> SMET mevcut</div>
              <div className="flex items-center gap-1"><FileText className="w-3 h-3" /> PRO çıktısı mevcut</div>
            </div>
          )}
          {nivizExpanded && screenshotUrl && simulationId && (
            <NivizInlinePanel simulationId={simulationId} screenshotUrl={screenshotUrl} />
          )}
        </div>

        {/* Risk Analizine Devam */}
        <div style={{
          ...cardStyle,
          background: 'rgba(10, 5, 0, 0.75)',
          border: '1px solid rgba(251,146,60,0.2)',
        }}
          onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(251,146,60,0.4)' }}
          onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(251,146,60,0.2)' }}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(251,146,60,0.1)', border: '1px solid rgba(251,146,60,0.25)' }}>
                <ArrowRight className="w-5 h-5 text-orange-300" />
              </div>
              <div>
                <h3 style={{ fontFamily: bebas, fontSize: '1.35rem', letterSpacing: '0.1em', color: 'rgba(220,235,248,0.95)' }}>
                  Risk Analizine Devam Et
                </h3>
                <p style={{ fontFamily: sans, fontSize: '0.95rem', color: 'rgba(180,160,120,0.7)', marginTop: '4px' }}>
                  3D arazi tarama ve çığ riski tespiti
                </p>
              </div>
            </div>
            <button
              onClick={onNextToRiskScanner}
              disabled={snowpackStatus !== 'completed'}
              className="flex items-center gap-2 px-8 py-3 rounded-xl text-white transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
              style={{ fontFamily: bebas, fontSize: '1rem', letterSpacing: '0.18em', background: 'linear-gradient(135deg, #f97316, #f59e0b)', boxShadow: '0 0 20px rgba(249,115,22,0.25)' }}
            >
              Sonraki Adım
              <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </button>
          </div>
        </div>

      </div>
    </div>
  )
}

function StatusPill({ status, variant }: { status: string; variant: string }) {
  const sans = "'Inter', 'Segoe UI', system-ui, sans-serif"
  const getStyle = (): React.CSSProperties => {
    if (variant === 'ready' || variant === 'completed')
      return { background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)', color: 'rgba(134,239,172,0.9)' }
    if (variant === 'generating' || variant === 'running')
      return { background: 'rgba(251,146,60,0.1)', border: '1px solid rgba(251,146,60,0.3)', color: 'rgba(253,186,116,0.9)' }
    return { background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.1)', color: 'rgba(160,170,180,0.7)' }
  }
  return (
    <div style={{ fontFamily: sans, fontSize: '0.78rem', fontWeight: 500, whiteSpace: 'nowrap', padding: '5px 14px', borderRadius: '99px', ...getStyle() }}>
      {status}
    </div>
  )
}