interface ProgressModalProps {
  isOpen: boolean
  progress: number
  message: string
  stage: 'starting' | 'running' | 'saving' | 'done'
}


export function ProgressModal({ isOpen, progress, message, stage }: ProgressModalProps) {
  if (!isOpen) return null

  // Adimlar backend'in bildirdigi gercek asamaya gore isaretlenir
  const order = ['starting', 'running', 'saving', 'done']
  const at = order.indexOf(stage)
  const steps = [
    { doneAt: 1, label: 'Meteorolojik veri ve başlangıç profili hazırlandı' },
    { doneAt: 2, label: 'Kar modeli saat saat hesaplanıyor' },
    { doneAt: 3, label: 'Sonuç dosyaları kaydediliyor' },
  ]

  return (
    <div className="app-popup" style={{
      position: 'fixed', inset: 0, zIndex: 50,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'rgba(0,0,0,0.72)', backdropFilter: 'blur(6px)',
    }}>
      <div className="popup-box" style={{
        background: 'rgba(0,0,0,0.92)', backdropFilter: 'blur(12px)',
        borderRadius: '16px', border: '1px solid rgba(229,35,47,0.12)',
        padding: '2rem', width: '460px',
        boxShadow: '0 8px 40px rgba(0,0,0,0.5)',
      }}>

        {/* Spinner + başlık */}
        <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
          <div style={{
            width: '56px', height: '56px', borderRadius: '50%', margin: '0 auto 1rem',
            background: 'rgba(229,35,47,0.06)', border: '1px solid rgba(229,35,47,0.15)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}>
            <div style={{
              width: '32px', height: '32px', borderRadius: '50%',
              border: '2px solid transparent',
              borderBottomColor: 'rgba(229,35,47,0.8)',
              animation: 'spin 0.9s linear infinite',
            }} />
          </div>
          <p data-title style={{ fontSize: '0.95rem', fontWeight: 700, color: 'rgba(228,228,228,0.9)', letterSpacing: '0.08em', marginBottom: '0.4rem' }}>
            Snowpack Simülasyonu Çalışıyor
          </p>
          <p style={{ fontSize: '0.78rem', color: 'rgba(160,160,160,0.55)', letterSpacing: '0.08em' }}>
            {message}
          </p>
        </div>

        {/* Progress bar */}
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
            <span data-dim>İlerleme</span>
            <span data-accent style={{ fontWeight: 700 }}>%{progress}</span>
          </div>
          <div style={{ height: '3px', background: 'rgba(255,255,255,0.05)', borderRadius: '99px', overflow: 'hidden' }}>
            <div style={{
              height: '100%',
              width: `${progress}%`,
              background: 'linear-gradient(90deg, rgba(229,35,47,0.9), rgba(229,35,47,0.9))',
              borderRadius: '99px',
              transition: 'width 0.5s ease-out',
              boxShadow: '0 0 8px rgba(229,35,47,0.4)',
            }} />
          </div>
        </div>

        {/* Adımlar */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
          {steps.map(({ doneAt, label }) => {
            const done = at >= doneAt
            return (
              <div key={label} style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                <span {...(done ? { 'data-accent': '' } : { 'data-dim': '' })} style={{ width: '16px', textAlign: 'center', fontWeight: 700 }}>
                  {done ? '✓' : '○'}
                </span>
                <span {...(done ? {} : { 'data-dim': '' })} style={{ fontWeight: done ? 600 : 400 }}>{label}</span>
              </div>
            )
          })}
        </div>
      </div>

      <style jsx global>{`
        @keyframes spin { to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}