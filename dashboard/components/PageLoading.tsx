// Bütün sayfalarda aynı yükleniyor ekranı: beyaz zemin, kırmızı dönen halka
export default function PageLoading({ text = 'Yükleniyor…', overlay = false }: { text?: string; overlay?: boolean }) {
  return (
    <div style={{
      position: overlay ? 'absolute' : 'fixed', inset: 0, zIndex: overlay ? 50 : 1000,
      background: '#ffffff', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 14,
    }}>
      <div style={{
        width: 42, height: 42, borderRadius: '50%', border: '4px solid rgba(229,35,47,0.18)', borderTopColor: '#e5232f',
        animation: 'page-loading-spin 0.8s linear infinite',
      }} />
      <p style={{ margin: 0, fontSize: 15, fontWeight: 600, color: 'rgba(40,40,48,0.7)' }}>{text}</p>
      <style>{`@keyframes page-loading-spin { to { transform: rotate(360deg) } }`}</style>
    </div>
  )
}
