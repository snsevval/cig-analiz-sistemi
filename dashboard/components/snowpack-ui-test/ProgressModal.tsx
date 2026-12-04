interface ProgressModalProps {
  isOpen: boolean
  progress: number
  message: string
}

const mono = "'Bebas Neue', sans-serif"

export function ProgressModal({ isOpen, progress, message }: ProgressModalProps) {
  if (!isOpen) return null

  const steps = [
    { threshold: 20, label: 'SMET verisi yükleniyor' },
    { threshold: 40, label: 'Kar katmanları başlatılıyor' },
    { threshold: 60, label: 'Isı transferi hesaplanıyor' },
    { threshold: 80, label: 'Kar oturması hesaplanıyor' },
    { threshold: 100, label: 'Çıktı dosyaları oluşturuluyor' },
  ]

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 50,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'rgba(0,0,0,0.72)', backdropFilter: 'blur(6px)',
    }}>
      <div style={{
        background: 'rgba(0,0,0,0.92)', backdropFilter: 'blur(12px)',
        borderRadius: '16px', border: '1px solid rgba(100,180,220,0.12)',
        padding: '2rem', width: '460px',
        boxShadow: '0 8px 40px rgba(0,0,0,0.5)',
        fontFamily: mono,
      }}>

        {/* Spinner + başlık */}
        <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
          <div style={{
            width: '56px', height: '56px', borderRadius: '50%', margin: '0 auto 1rem',
            background: 'rgba(0,229,255,0.06)', border: '1px solid rgba(0,229,255,0.15)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}>
            <div style={{
              width: '32px', height: '32px', borderRadius: '50%',
              border: '2px solid transparent',
              borderBottomColor: 'rgba(0,229,255,0.8)',
              animation: 'spin 0.9s linear infinite',
            }} />
          </div>
          <p style={{ fontSize: '0.95rem', fontWeight: 700, color: 'rgba(200,225,245,0.9)', letterSpacing: '0.08em', marginBottom: '0.4rem' }}>
            Snowpack Simülasyonu Çalışıyor
          </p>
          <p style={{ fontSize: '0.78rem', color: 'rgba(120,160,200,0.55)', letterSpacing: '0.08em' }}>
            {message}
          </p>
        </div>

        {/* Progress bar */}
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.55rem', letterSpacing: '0.12em', color: 'rgba(120,160,200,0.5)', textTransform: 'uppercase' }}>İlerleme</span>
            <span style={{ fontSize: '0.6rem', letterSpacing: '0.1em', color: 'rgba(0,229,255,0.85)', fontWeight: 700 }}>{progress}%</span>
          </div>
          <div style={{ height: '3px', background: 'rgba(255,255,255,0.05)', borderRadius: '99px', overflow: 'hidden' }}>
            <div style={{
              height: '100%',
              width: `${progress}%`,
              background: 'linear-gradient(90deg, rgba(0,191,165,0.9), rgba(0,229,255,0.9))',
              borderRadius: '99px',
              transition: 'width 0.5s ease-out',
              boxShadow: '0 0 8px rgba(0,229,255,0.4)',
            }} />
          </div>
        </div>

        {/* Adımlar */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
          {steps.map(({ threshold, label }) => {
            const done = progress >= threshold
            return (
              <div key={label} style={{
                display: 'flex', alignItems: 'center', gap: '0.6rem',
                fontSize: '0.55rem', letterSpacing: '0.08em',
                color: done ? 'rgba(0,191,165,0.85)' : 'rgba(120,160,200,0.35)',
                transition: 'color 0.4s',
              }}>
                <span style={{ fontSize: '0.6rem', width: '12px', textAlign: 'center' }}>
                  {done ? '✓' : '○'}
                </span>
                {label}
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