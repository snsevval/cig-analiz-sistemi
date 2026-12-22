'use client'

// Rehber: sistemin içinde adım adım kullanım turu.
// Ekran kararır, tıklanacak yer aydınlık kalır; yanındaki kart ne yapılacağını yazar.
// Kullanıcı kendisi tıklar, ekran değişince rehber kendiliğinden ilerler.
// "Serbest" adımlarda ekran kararmaz: kullanıcı haritayı rahatça inceler, hazır olunca devam eder.
// × rehberi duraklatır; "?" ile kaldığı yerden devam edilir.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { TASKS, type Task } from './tasks'
import { visible } from './dom'
import { setAnswers, type Answers } from './answers'

const KEY = 'meteosens-guide'
const CARD_WIDTH = 340
const GAP = 14
const Z = 2147483000

// Düğme çoğu sayfada sol altta; orada başka bir şey olan sayfalarda yeri değişir
const BUTTON_POSITION: Record<string, CSSProperties> = {
  default: { left: 18, bottom: 18 },
  '/analytics/risk-scanner': { left: 18, top: 18 },
  '/analytics/simulation': { left: '50%', bottom: 16, transform: 'translateX(-50%)' },
}

const C = {
  glass: '#0b0b0d',
  border: 'rgba(255, 255, 255, 0.12)',
  text: 'rgba(245, 245, 247, 0.95)',
  dim: 'rgba(200, 200, 208, 0.72)',
  accent: '#e5232f',
  accentSoft: 'rgba(229, 35, 47, 0.14)',
}

interface Entry {
  forward: boolean; fresh: boolean; wasDone: boolean; scrolled: boolean
  /** Adıma girildiğinde izlenen değer (ör. seçili istasyon); değişince adım tamamlanmış sayılır */
  watched?: string
  /** Sonraki adımların girişteki durumu: kullanıcı ileri atlarsa rehber onu takip eder */
  ahead?: { k: number; done: boolean; reached: boolean }[]
}
interface Saved { id: string; i: number; answers?: Answers; paused?: boolean }

export default function Guide() {
  const pathname = usePathname()
  const router = useRouter()
  const [mounted, setMounted] = useState(false)
  const [listOpen, setListOpen] = useState(false)
  const [task, setTask] = useState<Task | null>(null)
  const [idx, setIdx] = useState(0)
  const [paused, setPaused] = useState(false)
  const [answers, setAnswerState] = useState<Answers>({})
  const [rect, setRect] = useState<DOMRect | null>(null)
  const [stepDone, setStepDone] = useState(false)
  const [stepReady, setStepReady] = useState(true)
  // Bilgi adımında istenen şey yapılınca (ör. 360° düğmesine basılınca) karartma kalkar
  const [lit, setLit] = useState(false)
  const [cardSize, setCardSize] = useState({ w: CARD_WIDTH, h: 220 })
  const cardRef = useRef<HTMLDivElement>(null)
  // Geri dönülen adım "zaten yapılmış" diye hemen geçilmesin diye adıma nasıl girildiğini tutar
  const entry = useRef<Entry>(freshEntry(true))
  const current = useRef({ task, idx, answers })
  current.current = { task, idx, answers }
  setAnswers(answers)

  /** Rehberi tümüyle bitirir (kayıt silinir) */
  const stop = useCallback(() => {
    setTask(null)
    setPaused(false)
    setRect(null)
    setAnswerState({})
    sessionStorage.removeItem(KEY)
  }, [])

  const go = useCallback((i: number) => {
    const { task: t, idx: from } = current.current
    if (!t) return
    if (i >= t.steps.length) { stop(); return }
    entry.current = freshEntry(i >= from)
    setLit(false)
    setIdx(Math.max(0, i))
  }, [stop])

  const start = (t: Task) => {
    entry.current = freshEntry(true)
    setListOpen(false)
    setAnswerState({})
    setPaused(false)
    setTask(t)
    setIdx(0)
  }

  const resume = () => {
    entry.current = freshEntry(true)
    setListOpen(false)
    setPaused(false)
  }

  const answer = (key: string, value: string) => {
    const next = { ...current.current.answers, [key]: value }
    setAnswers(next)          // sonraki adımın koşulu hemen yeni cevabı görsün
    setAnswerState(next)
    go(current.current.idx + 1)
  }

  // Sayfa yenilense de rehber kaldığı adımdan devam eder
  useEffect(() => {
    setMounted(true)
    try {
      const saved: Saved | null = JSON.parse(sessionStorage.getItem(KEY) || 'null')
      const t = saved && TASKS.find(x => x.id === saved.id)
      if (t && saved) {
        setTask(t)
        setIdx(Math.min(saved.i ?? 0, t.steps.length - 1))
        setAnswerState(saved.answers ?? {})
        setPaused(!!saved.paused)
      }
    } catch { /* kayıt yok */ }
  }, [])

  useEffect(() => {
    if (task) sessionStorage.setItem(KEY, JSON.stringify({ id: task.id, i: idx, answers, paused } satisfies Saved))
  }, [task, idx, answers, paused])

  // Adımı izle: atlanacak mı, tamamlandı mı, aydınlatılacak öğe nerede
  useEffect(() => {
    if (!task || paused) return
    const tick = () => {
      const step = task.steps[idx]
      const e = entry.current
      if (e.fresh) {
        e.fresh = false
        const hidden = step.when && !step.when(current.current.answers)
        if (hidden || step.skip?.()) { go(e.forward || idx === 0 ? idx + 1 : idx - 1); return }
        e.wasDone = !!step.done?.()
        if (e.forward && e.wasDone) { go(idx + 1); return }
        e.watched = step.watch?.()
        e.ahead = upcoming(task, idx, current.current.answers).map(k => ({
          k, done: !!task.steps[k].done?.(), reached: !!task.steps[k].reached?.(),
        }))
      }
      const changed = e.watched !== undefined && step.watch?.() !== e.watched
      // İzlenen değer değişince: bilgi adımında yalnız karartma kalkar, diğerlerinde adım tamamlanır
      if (changed && step.next) setLit(true)
      const done = !!step.done?.() || (changed && !step.next)
      if (done && !e.wasDone) { go(idx + 1); return }

      // Kullanıcı rehberin "İleri"sini beklemeden işi kendisi yaptıysa (ör. ANALİZİ BAŞLAT'a bastıysa)
      // ilgili sonraki adımı bulup oraya geçer
      for (const a of e.ahead ?? []) {
        const s = task.steps[a.k]
        if (!a.done && s.done?.()) { go(a.k + 1); return }
        if (!a.reached && s.reached?.()) { go(a.k); return }
      }
      e.wasDone = done
      setStepDone(done)
      setStepReady(step.ready ? step.ready() : true)

      const el = step.find?.()
      const r = el && visible(el) ? el.getBoundingClientRect() : null
      if (el && r && !e.scrolled) {
        e.scrolled = true
        if (r.bottom > innerHeight || r.top < 0) el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      }
      setRect(prev => (
        prev && r && Math.abs(prev.x - r.x) < 1 && Math.abs(prev.y - r.y) < 1 &&
        Math.abs(prev.width - r.width) < 1 && Math.abs(prev.height - r.height) < 1
      ) || (!prev && !r) ? prev : r)
    }
    tick()
    const timer = setInterval(tick, 200)
    return () => clearInterval(timer)
  }, [task, idx, go, pathname, paused])

  useLayoutEffect(() => {
    const el = cardRef.current
    if (!el) return
    const w = el.offsetWidth, h = el.offsetHeight
    if (w !== cardSize.w || h !== cardSize.h) setCardSize({ w, h })
  })

  // Giriş ekranında ve ana sayfada (CRYO) rehber gösterilmez
  if (!mounted || pathname.startsWith('/login') || pathname === '/') return null

  const buttonStyle = BUTTON_POSITION[pathname] ?? BUTTON_POSITION.default
  const step = task && !paused ? task.steps[idx] : undefined
  const free = !!step?.free || lit
  const choosing = !!step?.choices
  const waiting = !!step && !step.next && !!step.done && !step.find && !choosing
  const needsClick = !!step && !step.next && !!step.find && !stepDone && !choosing
  const canGoNext = !!step && !choosing && ((step.next && stepReady) || stepDone)
  const lastStep = !!task && idx === task.steps.length - 1

  return (
    <>
      {/* Karartma: aydınlatılacak öğe varsa çevresindeki dört şerit, yoksa tüm ekran.
          (Dev bir gölge yerine şerit kullanılır; 3D haritaların üstünde tarayıcıyı yormaz.)
          Serbest adımlarda ekran kararmaz, yalnız ilgili yer çerçevelenir. */}
      {step && !free && (rect ? (
        dimBands(rect).map((band, i) => <div key={i} style={{ ...dim, ...band }} />)
      ) : (
        <div style={{ ...dim, inset: 0 }} />
      ))}
      {step && rect && (
        <div id="guide-spot" style={{
          position: 'fixed', zIndex: Z, pointerEvents: 'none',
          left: rect.left - PAD, top: rect.top - PAD, width: rect.width + 2 * PAD, height: rect.height + 2 * PAD,
          borderRadius: 8, border: `2px solid ${C.accent}`, boxShadow: '0 0 18px rgba(229, 35, 47, 0.5)',
        }} />
      )}

      {/* Adım kartı */}
      {task && step && (
        <div ref={cardRef} style={{
          ...glass, ...(free ? dockCard(buttonStyle, cardSize) : placeCard(rect, cardSize)),
          position: 'fixed', zIndex: Z + 1, width: CARD_WIDTH,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
            <span style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase', color: C.dim }}>
              Rehber · {task.title}
            </span>
            <button type="button" aria-label="Rehberi duraklat" title="Duraklat (? ile kaldığın yerden devam edersin)"
              onClick={() => setPaused(true)} style={iconButton}>×</button>
          </div>

          <div style={{ height: 3, background: 'rgba(255,255,255,0.06)', borderRadius: 2, marginBottom: 12 }}>
            <div style={{ height: '100%', width: `${((idx + 1) / task.steps.length) * 100}%`, background: C.accent, borderRadius: 2, transition: 'width 0.3s' }} />
          </div>

          <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
            <h4 style={{ fontSize: 20, fontWeight: 700, color: C.text, margin: 0 }}>{step.title}</h4>
            <span style={{ fontSize: 13, color: C.dim, whiteSpace: 'nowrap' }}>{idx + 1} / {task.steps.length}</span>
          </div>
          <p style={{ fontSize: 15, lineHeight: 1.5, color: C.text, margin: '8px 0 0' }} dangerouslySetInnerHTML={{ __html: step.text }} />

          {/* Seçenekli soru: cevaba göre sonraki adımlar değişir */}
          {step.choices && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 12 }}>
              {step.choices.options.map(o => {
                const picked = answers[step.choices!.key] === o.value
                return (
                  <button key={o.value} type="button" onClick={() => answer(step.choices!.key, o.value)}
                    style={{ ...taskButton, borderColor: picked ? C.accent : C.border, background: picked ? C.accentSoft : taskButton.background }}
                    onMouseEnter={e => { e.currentTarget.style.background = C.accentSoft; e.currentTarget.style.borderColor = C.accent }}
                    onMouseLeave={e => { e.currentTarget.style.background = picked ? C.accentSoft : 'rgba(255,255,255,0.03)'; e.currentTarget.style.borderColor = picked ? C.accent : C.border }}>
                    <b style={{ display: 'block', fontSize: 15, color: C.text, fontWeight: 600 }}>{o.label}</b>
                    {o.desc && <small style={{ display: 'block', fontSize: 13, color: C.dim, marginTop: 2 }}>{o.desc}</small>}
                  </button>
                )
              })}
            </div>
          )}

          {needsClick && rect && <p style={{ ...hint, color: '#ff5a64' }}>{free ? 'Çerçeveli yere tıkla' : 'Aydınlık yere tıkla →'}</p>}
          {waiting && !stepDone && <p style={{ ...hint, color: C.dim }}><span className="guide-spin" /> Bekleniyor…</p>}
          {step.next && step.ready && !stepReady && step.readyHint && <p style={{ ...hint, color: '#ff5a64' }}>{step.readyHint}</p>}

          {step.open && !stepDone && (
            <button type="button" onClick={() => router.push(step.open!.href())} style={{ ...primary, width: '100%', marginTop: 12 }}>
              {step.open.label} →
            </button>
          )}

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 14 }}>
            {idx > 0 && (
              <button type="button" aria-label="Önceki adım" title="Önceki adım" onClick={() => go(idx - 1)}
                style={{ background: 'none', border: 'none', color: C.text, cursor: 'pointer', fontSize: 22, padding: '2px 6px', lineHeight: 1 }}>←</button>
            )}
            {canGoNext && (
              <button type="button" onClick={() => go(idx + 1)} style={{ ...primary, marginLeft: 'auto' }}>
                {lastStep ? 'Bitir' : `${step.nextLabel ?? 'İleri'} →`}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Görev listesi */}
      {listOpen && (
        <div style={{ ...glass, ...buttonStyle, transform: undefined, position: 'fixed', zIndex: Z + 2, width: 330, ...listOffset(buttonStyle) }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase', color: C.dim }}>Rehber</span>
            <button type="button" aria-label="Listeyi kapat" onClick={() => setListOpen(false)} style={iconButton}>×</button>
          </div>

          {task && (
            <div style={{ marginBottom: 14 }}>
              <button type="button" onClick={resume} style={{ ...primary, width: '100%', textAlign: 'left' }}>
                <span style={{ display: 'block' }}>Kaldığın yerden devam et →</span>
                <small style={{ display: 'block', fontSize: 13, fontWeight: 500, opacity: 0.9, marginTop: 2 }}>
                  {task.title} · {idx + 1}/{task.steps.length}: {task.steps[idx].title}
                </small>
              </button>
              <button type="button" onClick={() => { stop(); setListOpen(false) }}
                style={{ background: 'none', border: 'none', color: C.dim, cursor: 'pointer', fontSize: 13, padding: '8px 0 0', textDecoration: 'underline' }}>
                Rehberi bitir
              </button>
            </div>
          )}

          <h4 style={{ fontSize: 20, fontWeight: 700, color: C.text, margin: '0 0 4px' }}>{task ? 'Ya da yeni bir görev' : 'Ne yapmak istiyorsun?'}</h4>
          <p style={{ fontSize: 15, color: C.dim, margin: '0 0 12px' }}>Bir görev seç, adım adım göstereyim.</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {TASKS.map(t => (
              <button key={t.id} type="button" onClick={() => start(t)} style={taskButton}
                onMouseEnter={e => { e.currentTarget.style.background = C.accentSoft; e.currentTarget.style.borderColor = C.accent }}
                onMouseLeave={e => { e.currentTarget.style.background = 'rgba(255,255,255,0.03)'; e.currentTarget.style.borderColor = C.border }}>
                <b style={{ display: 'block', fontSize: 15, color: C.text, fontWeight: 600 }}>{t.title}</b>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Rehber: düğme görünümü yok, yalnız kırmızı "?" simgesi. Açık görev varken önce onu duraklatır. */}
      <button id="guide-button" type="button" aria-label="Rehber" title={task && paused ? 'Rehber duraklatıldı: devam etmek için tıkla' : 'Rehber'}
        onClick={() => { if (task && !paused) setPaused(true); setListOpen(o => !o) }}
        style={{
          ...buttonStyle, position: 'fixed', zIndex: Z + 2, width: 44, height: 44, padding: 0, borderRadius: '50%',
          display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer',
          background: C.accent, border: '2px solid #ffffff', color: '#ffffff',
          fontSize: 22, fontWeight: 800, boxShadow: '0 4px 14px rgba(0,0,0,0.35)',
        }}>
        ?
        {/* Duraklatılmış görev varsa küçük bir işaret */}
        {task && paused && (
          <span style={{ position: 'absolute', top: -3, right: -3, width: 13, height: 13, borderRadius: '50%', background: '#ffffff', border: `3px solid ${C.accent}` }} />
        )}
      </button>

      <style>{`
        .guide-spin { display: inline-block; width: 11px; height: 11px; margin-right: 6px; vertical-align: -1px;
          border: 2px solid rgba(200,200,208,0.3); border-top-color: #e5232f; border-radius: 50%;
          animation: guide-spin 0.8s linear infinite; }
        @keyframes guide-spin { to { transform: rotate(360deg) } }
        #guide-button, #guide-button * { cursor: pointer !important; }
      `}</style>
    </>
  )
}

const freshEntry = (forward: boolean): Entry => ({ forward, fresh: true, wasDone: false, scrolled: false })

/** Şu anki adımdan sonra gelen, kullanıcının cevaplarına göre gösterilecek birkaç adım */
function upcoming(task: Task, idx: number, answers: Answers): number[] {
  const out: number[] = []
  for (let k = idx + 1; k < task.steps.length && out.length < 6; k++) {
    const s = task.steps[k]
    if (s.when && !s.when(answers)) continue
    if (s.done || s.reached) out.push(k)
  }
  return out
}

/* ---------- konumlandırma ---------- */

const PAD = 6

/** Aydınlık alanın üstü, altı, solu ve sağı */
function dimBands(r: DOMRect): CSSProperties[] {
  const top = Math.max(0, r.top - PAD), bottom = r.bottom + PAD
  const left = Math.max(0, r.left - PAD), right = r.right + PAD
  return [
    { left: 0, right: 0, top: 0, height: top },
    { left: 0, right: 0, top: bottom, bottom: 0 },
    { left: 0, width: left, top, height: bottom - top },
    { left: right, right: 0, top, height: bottom - top },
  ]
}

/** Kartı aydınlatılan öğenin sağına, soluna, altına ya da üstüne, ekrana sığacak şekilde koyar */
function placeCard(r: DOMRect | null, size: { w: number; h: number }): CSSProperties {
  const vw = innerWidth, vh = innerHeight, m = 12
  const { w, h } = size
  if (!r) return { left: (vw - w) / 2, top: Math.max(m, (vh - h) / 2) }

  const clampTop = (t: number) => Math.min(Math.max(m, t), vh - h - m)
  const clampLeft = (l: number) => Math.min(Math.max(m, l), vw - w - m)
  const midTop = clampTop(r.top + r.height / 2 - h / 2)
  const midLeft = clampLeft(r.left + r.width / 2 - w / 2)

  if (r.right + GAP + w <= vw - m) return { left: r.right + GAP, top: midTop }
  if (r.left - GAP - w >= m) return { left: r.left - GAP - w, top: midTop }
  if (r.bottom + GAP + h <= vh - m) return { left: midLeft, top: r.bottom + GAP }
  if (r.top - GAP - h >= m) return { left: midLeft, top: r.top - GAP - h }
  // Öğe ekranı kaplıyorsa (ör. harita) kart sol alt köşede, rehber düğmesinin üstünde durur
  return { left: 16, top: vh - h - 72 }
}

/** Serbest adımda kart, rehber düğmesinin yanındaki köşeye çekilir; ekranın geri kalanı kullanıcıya kalır */
function dockCard(pos: CSSProperties, size: { h: number }): CSSProperties {
  if (pos.top !== undefined) return { left: 16, top: 74 }
  if (pos.left === '50%') return { left: 16, top: Math.max(12, innerHeight - size.h - 16) }
  return { left: 16, top: Math.max(12, innerHeight - size.h - 72) }
}

/** Görev listesi düğmenin hemen üstünde ya da altında açılır */
function listOffset(pos: CSSProperties): CSSProperties {
  if (pos.bottom !== undefined) return { bottom: 72, top: undefined, left: pos.left === '50%' ? 'calc(50% - 165px)' : pos.left }
  return { top: 72, bottom: undefined }
}

/* ---------- stiller ---------- */
const dim: CSSProperties = { position: 'fixed', zIndex: Z, pointerEvents: 'none', background: 'rgba(2, 6, 14, 0.62)' }
const glass: CSSProperties = {
  background: C.glass,
  border: `1px solid ${C.border}`,
  borderRadius: 14,
  padding: 16,
  backdropFilter: 'blur(18px)',
  WebkitBackdropFilter: 'blur(18px)',
  boxShadow: '0 12px 40px rgba(0,0,0,0.55)',
  color: C.text,
  fontFamily: "'Inter', system-ui, sans-serif",
  textAlign: 'left',
  maxHeight: 'calc(100vh - 24px)',
  overflowY: 'auto',
}
const button: CSSProperties = { borderRadius: 8, padding: '9px 16px', fontSize: 15, cursor: 'pointer', fontFamily: 'inherit' }
const primary: CSSProperties = { ...button, background: C.accent, border: `1px solid ${C.accent}`, color: '#ffffff', fontWeight: 700 }
const iconButton: CSSProperties = { background: 'none', border: 'none', color: C.dim, fontSize: 20, lineHeight: 1, cursor: 'pointer', padding: '0 2px' }
const hint: CSSProperties = { fontSize: 15, margin: '10px 0 0', fontWeight: 600 }
const taskButton: CSSProperties = { textAlign: 'left', padding: '10px 12px', borderRadius: 9, background: 'rgba(255,255,255,0.03)', border: `1px solid ${C.border}`, cursor: 'pointer', fontFamily: 'inherit', transition: 'all 0.15s' }
