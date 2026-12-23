'use client'

import PageLoading from '@/components/PageLoading'
import { TERRAIN_URL } from '@/lib/config'
import { useEffect, useRef, useState, useCallback, Suspense } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { ArrowLeft, Upload, X, FileWarning } from 'lucide-react'
import { PageHeader, BarDivider, barStyle } from '@/components/theme/RedTheme'

const mono  = "'Share Tech Mono', 'Courier New', monospace"
const bebas = "'Bebas Neue', 'Impact', sans-serif"

const N        = 128
const SIZE     = 200
const dx       = SIZE / (N - 1)
const CFL      = 0.45
// Fizik sabitleri (Voellmy–Salm, RAMMS benzeri)
const G        = 9.81
const MU       = 0.25     // hareket halindeki Coulomb sürtünmesi (kuru yoğun çığ: 0.15–0.3)
const MU_S     = 0.45     // durgun sürtünme: duran kar ~24°'den düz yerde yığın olarak kalır
const K_P      = 0.5      // toprak basıncı katsayısı (Savage–Hutter): kar su gibi yayılmaz
const XI       = 1500     // türbülans katsayısı (m/s²)
const VEX      = 1.5      // ekranda arazi yükseklik abartısı
const SNOW_VEX = 8        // ekranda kar kalınlığı abartısı (fizik etkilenmez)
const MAX_PARTICLES = 3000   // ekranda kar topakları (görünüm; fizik ızgarada hesaplanır)
const STOP_RATIO    = 0.05   // toplam momentum en yüksek değerinin %5'ine inince akış durur

const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x))
const idx   = (i: number, j: number) => i * N + j

function sampleBilinear(arr: Float32Array, x: number, y: number) {
  x = clamp(x, 0, N - 1); y = clamp(y, 0, N - 1)
  const x0 = Math.floor(x), y0 = Math.floor(y)
  const x1 = Math.min(x0 + 1, N - 1), y1 = Math.min(y0 + 1, N - 1)
  const sx = x - x0, sy = y - y0
  const a = arr[idx(x0, y0)], b2 = arr[idx(x1, y0)]
  const c = arr[idx(x0, y1)], d  = arr[idx(x1, y1)]
  return (a * (1 - sx) + b2 * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy
}

function safe(val: number) { return Number.isFinite(val) ? val : 0 }

function momentumToColor(m: number, maxM: number) {
  const t = clamp(m / maxM, 0, 1)
  if (t < 0.5) { const s = t / 0.5; return { r: s, g: s, b: 1 - s * 0.5 } }
  const s = (t - 0.5) / 0.5
  return { r: 1, g: 1 - s, b: 0 }
}

// TIF Modal
interface TifModalProps {
  errorMsg: string
  onClose: () => void
  onLoad: (grid: Float32Array, n: number, minE: number, maxE: number, cellM: number) => void
}

function TifModal({ errorMsg, onClose, onLoad }: TifModalProps) {
  const [dragging, setDragging] = useState(false)
  const [fileName, setFileName] = useState<string | null>(null)
  const [loading,  setLoading]  = useState(false)
  const [parseErr, setParseErr] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const processFile = async (file: File) => {
    if (!file.name.match(/\.(tif|tiff)$/i)) {
      setParseErr('Lutfen .tif veya .tiff uzantili dosya secin.'); return
    }
    setFileName(file.name); setLoading(true); setParseErr(null)
    try {
      const formData = new FormData()
      formData.append('file', file)
      try {
        const res = await fetch(`${TERRAIN_URL}/terrain-upload`, { method: 'POST', body: formData })
        if (res.ok) {
          const json = await res.json()
          if (!json.error) {
            // satır = kuzey→güney, sütun = batı→doğu; ızgarada i = sütun, j = satır
            const el = json.elevation as number[][]; const grid = new Float32Array(N * N)
            for (let row = 0; row < N; row++) for (let col = 0; col < N; col++) grid[idx(col, row)] = el[row]?.[col] ?? json.min
            onLoad(grid, json.n, json.min, json.max, json.cell_m || 30)
            return
          }
        }
      } catch { /* backend yoksa client-side'a gec */ }

      let GeoTIFF: any = null
      try { GeoTIFF = await import('geotiff') } catch { /* paket yoksa hata */ }
      if (!GeoTIFF) throw new Error("geotiff paketi bulunamadi. 'npm install geotiff' komutunu calistirin.")

      const arrayBuffer = await file.arrayBuffer()
      const tiff  = await GeoTIFF.fromArrayBuffer(arrayBuffer)
      const image = await tiff.getImage()
      const data  = await image.readRasters({ interleave: true }) as Float32Array
      const width = image.getWidth(), height = image.getHeight()

      const grid = new Float32Array(N * N)
      for (let j = 0; j < N; j++) {
        for (let i = 0; i < N; i++) {
          const si = Math.round((i / (N - 1)) * (width  - 1))
          const sj = Math.round((j / (N - 1)) * (height - 1))
          grid[idx(i, j)] = data[sj * width + si] ?? 0
        }
      }
      let minE = Infinity, maxE = -Infinity
      for (const v of grid) { if (v < minE) minE = v; if (v > maxE) maxE = v }
      let cellM = 30
      try {
        const [rx, ry] = image.getResolution(); const bb = image.getBoundingBox()
        const geographic = Math.abs(rx) < 0.5
        const latC = (bb[1] + bb[3]) / 2
        const mx = Math.abs(rx) * (width / N) * (geographic ? 111320 * Math.cos(latC * Math.PI / 180) : 1)
        const my = Math.abs(ry) * (height / N) * (geographic ? 111320 : 1)
        if (mx > 0 && my > 0) cellM = Math.sqrt(mx * my)
      } catch { /* çözünürlük okunamazsa 30 m */ }
      onLoad(grid, N, minE, maxE, cellM)
    } catch (e: any) {
      setParseErr(e.message || 'Dosya okunamadi.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-popup" style={{ position: 'fixed', inset: 0, zIndex: 100, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(0,0,0,0.75)', backdropFilter: 'blur(6px)' }}>
      <div className="popup-box" style={{ width: '100%', maxWidth: '460px', margin: '1rem', background: 'rgba(0,0,0,0.92)', backdropFilter: 'blur(24px)', border: '1px solid rgba(229,35,47,0.15)', borderRadius: '12px', padding: '1.75rem', fontFamily: mono, position: 'relative' }}>
        <button onClick={onClose} style={{ position: 'absolute', top: '12px', right: '12px', background: 'none', border: 'none', cursor: 'pointer', color: 'rgba(229,35,47,0.4)' }}><X size={18} /></button>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '1rem' }}>
          <FileWarning size={20} style={{ color: 'rgba(251,146,60,0.85)', flexShrink: 0 }} />
          <div>
            <p data-title style={{ fontFamily: bebas, fontSize: '1.1rem', letterSpacing: '0.22em', color: 'rgba(251,146,60,0.9)', textTransform: 'uppercase' }}>Arazi Bulunamadi</p>
            <p style={{ fontFamily: mono, fontSize: '0.68rem', color: 'rgba(160,160,160,0.55)', marginTop: '2px', letterSpacing: '0.06em' }}>{errorMsg}</p>
          </div>
        </div>
        <p style={{ fontSize: '0.75rem', color: 'rgba(211,211,211,0.75)', marginBottom: '1.1rem', lineHeight: 1.7, letterSpacing: '0.04em' }}>
          Bu koordinat icin DEM verisi bulunamadi. GeoTIFF (.tif) dosyanizi yukleyerek simulasyona devam edebilirsiniz.
        </p>
        <div
          onDragOver={e => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={e => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files[0]; if (f) processFile(f) }}
          onClick={() => fileRef.current?.click()}
          style={{ border: `1px dashed ${dragging ? 'rgba(229,35,47,0.6)' : 'rgba(229,35,47,0.2)'}`, borderRadius: '8px', padding: '1.5rem', textAlign: 'center', cursor: 'pointer', background: dragging ? 'rgba(229,35,47,0.04)' : 'rgba(255,255,255,0.02)', transition: 'all 0.2s' }}
        >
          <Upload size={24} style={{ color: 'rgba(229,35,47,0.55)', margin: '0 auto 0.6rem', display: 'block' }} />
          {loading
            ? <p style={{ fontFamily: bebas, fontSize: '1rem', letterSpacing: '0.2em', color: 'rgba(229,35,47,0.7)' }}>ISLENIYOR...</p>
            : fileName
              ? <p style={{ fontSize: '0.8rem', color: 'rgba(229,35,47,0.85)', letterSpacing: '0.06em' }}>{fileName}</p>
              : <>
                  <p style={{ fontSize: '0.78rem', color: 'rgba(211,211,211,0.65)', letterSpacing: '0.05em' }}>.tif / .tiff dosyasini surekle birak</p>
                  <p style={{ fontSize: '0.68rem', color: 'rgba(146,146,146,0.45)', marginTop: '4px' }}>veya tikla</p>
                </>
          }
        </div>
        <input ref={fileRef} type="file" accept=".tif,.tiff" style={{ display: 'none' }} onChange={e => { const f = e.target.files?.[0]; if (f) processFile(f) }} />
        {parseErr && <p style={{ fontSize: '0.72rem', color: 'rgba(239,68,68,0.85)', marginTop: '0.75rem', textAlign: 'center', letterSpacing: '0.05em' }}>- {parseErr}</p>}
        <p style={{ fontSize: '0.63rem', color: 'rgba(139,139,139,0.4)', marginTop: '1rem', textAlign: 'center', lineHeight: 1.6, letterSpacing: '0.04em' }}>SRTM, ASTER veya herhangi bir yukseklik GeoTIFF dosyasi desteklenir.</p>
      </div>
    </div>
  )
}

// Ana Simulasyon
function SimulationContent() {
  const searchParams = useSearchParams()
  const router       = useRouter()
  const urlLat = searchParams.get('lat')
  const urlLon = searchParams.get('lon')

  const mountRef = useRef<HTMLDivElement>(null)
  const sceneRef = useRef<any>(null)
  const stateRef = useRef<any>(null)

  const [status,       setStatus]       = useState('Hazir')
  const [heatmapMode,  setHeatmapMode]  = useState(false)
  const [speed,        setSpeed]        = useState(1)   // oynatma hızı: 1 = gerçek zaman
  const [barrierMode,  setBarrierMode]  = useState(false)
  const [snowAmount,   setSnowAmount]   = useState(1.0)   // kopma kalınlığı (m)
  const [barrierW,     setBarrierW]     = useState(150)   // bariyer uzunluğu (m)
  const [barrierH,     setBarrierH]     = useState(8)     // bariyer yüksekliği (m)
  const [barrierAngle, setBarrierAngle] = useState(0)
  const [latVal,       setLatVal]       = useState(urlLat || '38.129')
  const [lonVal,       setLonVal]       = useState(urlLon || '42.808')
  const [showTifModal, setShowTifModal] = useState(false)
  const [tifErrorMsg,  setTifErrorMsg]  = useState('')

  const heatmapModeRef  = useRef(false)
  const speedRef        = useRef(1)
  const barrierModeRef  = useRef(false)
  const snowAmountRef   = useRef(1.0)
  const barrierWRef     = useRef(150)
  const barrierHRef     = useRef(8)
  const barrierAngleRef = useRef(0)

  useEffect(() => { heatmapModeRef.current  = heatmapMode  }, [heatmapMode])
  useEffect(() => { speedRef.current        = speed        }, [speed])
  useEffect(() => { barrierModeRef.current  = barrierMode  }, [barrierMode])
  useEffect(() => { snowAmountRef.current   = snowAmount   }, [snowAmount])
  useEffect(() => { barrierWRef.current     = barrierW     }, [barrierW])
  useEffect(() => { barrierHRef.current     = barrierH     }, [barrierH])
  useEffect(() => { barrierAngleRef.current = barrierAngle }, [barrierAngle])

  useEffect(() => {
    if (!sceneRef.current) return
    const { snowMat } = sceneRef.current
    snowMat.vertexColors = heatmapMode
    snowMat.color.set(heatmapMode ? 0xffffff : 0xf4f7ff)
    snowMat.needsUpdate = true
  }, [heatmapMode])

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) return
      if (e.key.toLowerCase() === 'r' && sceneRef.current) sceneRef.current.resetSimulation()
      if (e.key === 'Escape') setBarrierMode(false)
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])

  useEffect(() => {
    if (!mountRef.current) return
    let destroyed = false

    async function init() {
      const THREE = await import('three')
      // Fizik durumu (metre ve m²/s): Zm = arazi + bariyerler, base = yalnız arazi, h = kar kalınlığı, hu/hv = momentum
      const Zm = new Float32Array(N * N), base = new Float32Array(N * N), wall = new Float32Array(N * N)
      const h = new Float32Array(N * N), hu = new Float32Array(N * N), hv = new Float32Array(N * N)
      const fx = new Float32Array(3 * N * N), fy = new Float32Array(3 * N * N) // arayüz akıları
      const hmax = new Float32Array(N * N)                                       // ısı haritası: karın ulaştığı en yüksek kalınlık
      // kar yüzeyi engebesi (yalnız görünüm): rastgele değerler iki kez yumuşatılır → köşeli değil, dalgalı yüzey
      const lump = new Float32Array(N * N).map(() => Math.random())
      for (let pass = 0; pass < 3; pass++) {
        const tmp = lump.slice()
        for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
          let sum = 0
          for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) sum += tmp[idx(i + a, j + b)]
          lump[idx(i, j)] = sum / 9
        }
      }
      for (let k = 0; k < N * N; k++) lump[k] = 0.7 + (lump[k] - 0.5) * 1.6   // ~0.5–0.9 aralığında yumuşak değişim
      const drive = new Float32Array(N * N), spFlux = new Float32Array(N * N)  // durgun sürtünme için
      const st: any = { Zm, base, wall, h, hu, hv, hmax, cell: 30, minE: 0, animId: 0 }
      stateRef.current = st as any

      const scene    = new THREE.Scene()
      const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 2000)
      const renderer = new THREE.WebGLRenderer({ antialias: true })
      renderer.setSize(window.innerWidth, window.innerHeight)
      mountRef.current!.appendChild(renderer.domElement)

      scene.add(new THREE.AmbientLight(0xffffff, 0.35))
      const dir = new THREE.DirectionalLight(0xffffff, 0.85); dir.position.set(200, 300, 100); scene.add(dir)

      let camTheta = Math.PI / 4, camPhi = Math.PI / 5, camRadius = 350
      const camTarget = new THREE.Vector3(0, 20, 0)
      function updateCamera() {
        camPhi = clamp(camPhi, 0.05, Math.PI / 2 - 0.01)
        camera.position.set(
          camTarget.x + camRadius * Math.sin(camPhi) * Math.sin(camTheta),
          camTarget.y + camRadius * Math.cos(camPhi),
          camTarget.z + camRadius * Math.sin(camPhi) * Math.cos(camTheta)
        )
        camera.lookAt(camTarget)
      }
      updateCamera()

      const gridGeo = new THREE.PlaneGeometry(SIZE, SIZE, N - 1, N - 1); gridGeo.rotateX(-Math.PI / 2)
      const terrain = new THREE.Mesh(gridGeo.clone(), new THREE.MeshStandardMaterial({ color: 0x6b7280, roughness: 1.0, metalness: 0.0 }))
      scene.add(terrain)
      const barrierMeshes: any[] = []
      const snowMat  = new THREE.MeshStandardMaterial({ color: 0xf4f7ff, roughness: 0.95, metalness: 0.0, vertexColors: false })
      const snowMesh = new THREE.Mesh(gridGeo.clone(), snowMat); scene.add(snowMesh)

      // Kar topakları: akış alanının hızıyla taşınan parçacıklar (yuvarlanan, yığılan kar görünümü)
      const chunkGeo = new THREE.IcosahedronGeometry(0.6, 0)
      const chunkMat = new THREE.MeshStandardMaterial({ color: 0xf8fbff, roughness: 0.9, metalness: 0.0, flatShading: true })
      const chunks = new THREE.InstancedMesh(chunkGeo, chunkMat, MAX_PARTICLES)
      chunks.count = 0; scene.add(chunks)
      const px = new Float32Array(MAX_PARTICLES), py = new Float32Array(MAX_PARTICLES)
      const pz = new Float32Array(MAX_PARTICLES), psz = new Float32Array(MAX_PARTICLES), prot = new Float32Array(MAX_PARTICLES)
      let nP = 0, pNext = 0   // halka tampon: dolunca en eski topak yeniden kullanılır
      const dummy = new THREE.Object3D()
      function spawnChunk(x: number, y: number) {
        const n = nP < MAX_PARTICLES ? nP++ : (pNext = (pNext + 1) % MAX_PARTICLES)
        px[n] = x; py[n] = y; pz[n] = Math.random(); psz[n] = 0.5 + Math.random() * 1.0; prot[n] = Math.random() * Math.PI
      }

      // metre → sahne birimi
      const scale = () => SIZE / ((N - 1) * st.cell)
      const worldY = (zm: number) => (zm - st.minE) * scale() * VEX

      function drawTerrain() {
        const pos = terrain.geometry.attributes.position
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) pos.setY(j * N + i, worldY(base[idx(i, j)]))
        pos.needsUpdate = true; terrain.geometry.computeVertexNormals()
      }
      function drawSnow() {
        const pos = snowMesh.geometry.attributes.position, s = scale() * VEX * SNOW_VEX
        const heat = heatmapModeRef.current
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
          const k = idx(i, j), y = worldY(base[k])
          if (h[k] > hmax[k]) hmax[k] = h[k]
          // ısı haritasında çığın geçtiği iz de görünür; normalde ince kar yüzeyin altına gizlenir
          const shown = heat ? (hmax[k] > 0.05 ? Math.max(h[k], 0.3) : 0) : (h[k] > 0.02 ? h[k] * lump[k] : 0)
          pos.setY(j * N + i, shown > 0 ? y + 0.05 + shown * s : y - 0.5)
        }
        pos.needsUpdate = true; snowMesh.geometry.computeVertexNormals()
      }

      function applyElevationGrid(elev2D: number[][] | null, n2: number, minE: number, maxE: number, flatGrid?: Float32Array, cellM?: number) {
        Zm.fill(minE); wall.fill(0)
        if (flatGrid) {
          for (let k = 0; k < N * N; k++) Zm[k] = flatGrid[k]
        } else if (elev2D) {
          const off = Math.floor((N - n2) / 2)
          for (let row = 0; row < n2; row++) for (let col = 0; col < n2; col++) {
            const i = col + off, j = row + off
            if (i >= 0 && i < N && j >= 0 && j < N) Zm[idx(i, j)] = elev2D[row][col]
          }
        }
        base.set(Zm)
        st.cell = cellM && cellM > 0 ? cellM : 30
        st.minE = minE
        h.fill(0); hu.fill(0); hv.fill(0); hmax.fill(0); nP = 0; pNext = 0; flowing = false; peakMom = 0
        clearBarrierMeshes()
        camTarget.y = worldY((minE + maxE) / 2) * 0.5; updateCamera()
        drawTerrain(); drawSnow()
      }

      async function loadTerrain(lat: number, lon: number) {
        setStatus('Arazi yukleniyor...')
        const res = await fetch(`${TERRAIN_URL}/terrain?lat=${lat}&lon=${lon}&n=${N}`)
        if (!res.ok) throw new Error(`Backend yanit vermedi (${res.status})`)
        const json = await res.json()
        if (json.error) throw new Error(json.error)
        applyElevationGrid(json.elevation, json.n, json.min ?? 0, json.max ?? 1, undefined, json.cell_m)
        setStatus(`Arazi yuklendi. min=${Math.round(json.min)}m max=${Math.round(json.max)}m · hücre ${Math.round(st.cell)} m`)
      }

      function clearBarrierMeshes() {
        for (const g of barrierMeshes) {
          scene.remove(g)
          g.traverse((o: any) => { if (o.geometry) o.geometry.dispose() })
        }
        barrierMeshes.length = 0
      }

      /** Bariyer: uzunluk ve yükseklik metre; çizgi üzerindeki hücreler kesintisiz yükseltilir */
      function addBarrier(ci: number, cj: number, lengthM: number, heightM: number, angleDeg: number) {
        const ar = (angleDeg * Math.PI) / 180, ca = Math.cos(ar), sa = Math.sin(ar)
        const half = Math.max(lengthM, st.cell) / 2 / st.cell
        const steps = Math.max(2, Math.ceil(half * 4))
        const cells = new Set<number>()
        for (let t = -steps; t <= steps; t++) {
          const d = (t / steps) * half
          const i = clamp(Math.round(ci + d * ca), 1, N - 2), j = clamp(Math.round(cj + d * sa), 1, N - 2)
          cells.add(idx(i, j))
          // çaprazda köşeden sızmasın: komşu hücreyi de kapat
          if (Math.abs(ca) > 0.2 && Math.abs(sa) > 0.2) cells.add(idx(i, clamp(Math.round(cj + d * sa + 0.5 * Math.sign(sa)), 1, N - 2)))
        }
        for (const k of cells) {
          wall[k] = Math.max(wall[k], heightM)
          Zm[k] = base[k] + wall[k]
        }
        // görünüm: zemini sık aralıklarla izleyen tek parça, pürüzsüz duvar (basamaklı kutular yerine);
        // yükseklik kar kalınlığıyla aynı oranda büyütülür (fizik gerçek ölçüde)
        const s = scale(), step = SIZE / (N - 1)
        const hh = heightM * s * VEX * SNOW_VEX, thick = step * 0.45
        const nx = -sa * thick / 2, nz = ca * thick / 2
        const samples = Math.max(8, Math.ceil(half * 2 * 8))
        const pos: number[] = [], ind: number[] = []
        for (let t = 0; t <= samples; t++) {
          const d = -half + (2 * half * t) / samples
          const fi = clamp(ci + d * ca, 0, N - 1), fj = clamp(cj + d * sa, 0, N - 1)
          const x = fi * step - SIZE / 2, z = fj * step - SIZE / 2, y = worldY(sampleBilinear(base, fi, fj))
          pos.push(x + nx, y - 0.4, z + nz,  x + nx, y + hh, z + nz,  x - nx, y - 0.4, z - nz,  x - nx, y + hh, z - nz)
          if (t > 0) {
            const a = (t - 1) * 4, b = t * 4
            ind.push(a, b, a + 1, b, b + 1, a + 1)              // ön yüz
            ind.push(a + 2, a + 3, b + 2, b + 2, a + 3, b + 3)  // arka yüz
            ind.push(a + 1, b + 1, a + 3, b + 1, b + 3, a + 3)  // üst
          }
        }
        const last = samples * 4
        ind.push(0, 1, 2, 2, 1, 3, last, last + 2, last + 1, last + 2, last + 3, last + 1)  // uç kapakları
        const geo = new THREE.BufferGeometry()
        geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
        geo.setIndex(ind); geo.computeVertexNormals()
        const wallMesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xe8a33a, roughness: 0.6, metalness: 0.1, side: THREE.DoubleSide }))
        scene.add(wallMesh); barrierMeshes.push(wallMesh)
        setStatus(`Bariyer eklendi: ${Math.round(lengthM)} m uzunluk, ${Math.round(heightM)} m yükseklik`)
      }

      /** Kopma bölgesi: verilen kalınlıkta (m) kar, ~5 hücre yarıçapında */
      function addSnowAt(i0: number, j0: number, depthM: number) {
        const r = 5
        for (let dj = -r; dj <= r; dj++) for (let di = -r; di <= r; di++) {
          const i = i0 + di, j = j0 + dj
          if (i < 1 || i > N - 2 || j < 1 || j > N - 2) continue
          const w = Math.exp(-(di * di + dj * dj) / (2 * (r * 0.6) ** 2))
          if (w > 0.05) h[idx(i, j)] += depthM * w
        }
        // görünüm: kalınlıkla orantılı sayıda kar topağı
        const add = Math.min(MAX_PARTICLES - nP, Math.round(depthM * 160))
        for (let n = 0; n < add; n++) {
          const rr = r * 0.75 * Math.sqrt(Math.random()), th = Math.random() * Math.PI * 2
          spawnChunk(i0 + rr * Math.cos(th), j0 + rr * Math.sin(th))
        }
        peakMom = 0; flowing = true
      }

      // ── Fizik: derinlik ortalamalı akış + Voellmy sürtünmesi (RAMMS benzeri) ──
      // Kütle ve momentum taşınımı Rusanov akısıyla (kütle korunur). Yerçekimi kar YÜZEYİNİN eğimiyle
      // uygulanır (η = zemin + kar): çukurda duran kar dengede kalır, dik yamaçtaki ince kar tam
      // yerçekimini hisseder (yamaç boyunca g·sinθ). Bariyer: kar yüzeyi bariyer tepesinden alçaksa
      // geçemez; yüksekse yalnız fazlası aşar.
      const HMIN = 1e-3
      const HDEP = 0.05   // bundan ince kar hareket etmez, olduğu yere çökelir
      // bariyer: önündeki kar kalınlığı bariyer yüksekliğini aşmadıkça geçemez (yamaçta zemin farkından bağımsız)
      const blocked = (k: number, n: number) => wall[n] > 0 && wall[k] === 0 && h[k] < wall[n]

      function faceFlux(kl: number, kr: number, normalX: boolean, out: Float32Array, o: number) {
        // Yüzeye göre yeniden kurulmuş kalınlıklar: komşu zeminden (veya bariyer tepesinden) yüksekte kalan kar.
        // Sayısal yayılma bunlarla yapılır → kar yokuş yukarı yayılmaz, durgun havuz dengede kalır.
        let hl: number, hr: number
        if (wall[kl] > 0 || wall[kr] > 0) {
          // bariyer yüzü: yalnız bariyer yüksekliğini aşan kar kalınlığı geçer
          hl = wall[kr] > 0 && wall[kl] === 0 ? Math.max(0, h[kl] - wall[kr]) : h[kl]
          hr = wall[kl] > 0 && wall[kr] === 0 ? Math.max(0, h[kr] - wall[kl]) : h[kr]
        } else {
          // akı yeniden kurulmuş kalınlıklarla: kuru/alçak taraftan kar çıkmaz, kar yokuş yukarı yayılmaz
          const top = Math.max(base[kl], base[kr])
          hl = Math.max(0, base[kl] + h[kl] - top); hr = Math.max(0, base[kr] + h[kr] - top)
        }
        const nl = h[kl] > HMIN ? (normalX ? hu[kl] : hv[kl]) / h[kl] : 0, tl = h[kl] > HMIN ? (normalX ? hv[kl] : hu[kl]) / h[kl] : 0
        const nr = h[kr] > HMIN ? (normalX ? hu[kr] : hv[kr]) / h[kr] : 0, tr = h[kr] > HMIN ? (normalX ? hv[kr] : hu[kr]) / h[kr] : 0
        const a = Math.max(Math.abs(nl) + Math.sqrt(G * h[kl]), Math.abs(nr) + Math.sqrt(G * h[kr]))
        const f0 = 0.5 * (hl * nl + hr * nr) - 0.5 * a * (hr - hl)
        const fn = 0.5 * (hl * nl * nl + hr * nr * nr) - 0.5 * a * (hr * nr - hl * nl)
        const ft = 0.5 * (hl * nl * tl + hr * nr * tr) - 0.5 * a * (hr * tr - hl * tl)
        out[o] = f0
        if (normalX) { out[o + 1] = fn; out[o + 2] = ft } else { out[o + 1] = ft; out[o + 2] = fn }
      }

      function step(dt: number) {
        const dx = st.cell, c = dt / dx
        for (let i = 0; i < N - 1; i++) for (let j = 0; j < N; j++) { const k = idx(i, j); faceFlux(k, idx(i + 1, j), true, fx, 3 * k) }
        for (let i = 0; i < N; i++) for (let j = 0; j < N - 1; j++) { const k = idx(i, j); faceFlux(k, idx(i, j + 1), false, fy, 3 * k) }
        for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
          const k = idx(i, j), ox = 3 * k, oxm = 3 * idx(i - 1, j), oym = 3 * idx(i, j - 1)
          const h0 = h[k]
          h[k]  -= c * ((fx[ox] - fx[oxm]) + (fy[ox] - fy[oym]))
          hu[k] -= c * ((fx[ox + 1] - fx[oxm + 1]) + (fy[ox + 1] - fy[oym + 1]))
          hv[k] -= c * ((fx[ox + 2] - fx[oxm + 2]) + (fy[ox + 2] - fy[oym + 2]))
          spFlux[k] = h[k] > HMIN ? Math.hypot(hu[k], hv[k]) / h[k] : 0
          drive[k] = 0
          if (h0 <= HMIN) continue
          // yerçekimi: zemin eğimi (cos² ile yamaç boyunca g·sinθ) + kar yüzeyi eğimi (K_P ile azaltılmış basınç)
          const kE = idx(i + 1, j), kW = idx(i - 1, j), kN = idx(i, j + 1), kS = idx(i, j - 1)
          const gx = (base[kE] - base[kW]) / (2 * dx), gy = (base[kN] - base[kS]) / (2 * dx)
          const c2 = 1 / (1 + gx * gx + gy * gy)
          const hE = wall[kE] > 0 ? h0 : h[kE], hW = wall[kW] > 0 ? h0 : h[kW]
          const hN = wall[kN] > 0 ? h0 : h[kN], hS = wall[kS] > 0 ? h0 : h[kS]
          const ax = G * (gx * c2 + K_P * (hE - hW) / (2 * dx)), ay = G * (gy * c2 + K_P * (hN - hS) / (2 * dx))
          drive[k] = Math.hypot(ax, ay)
          hu[k] -= dt * h0 * ax
          hv[k] -= dt * h0 * ay
        }
        // kenarlar: dışarı akan kar alandan çıkar
        for (let t = 0; t < N; t++) for (const k of [idx(t, 0), idx(t, N - 1), idx(0, t), idx(N - 1, t)]) { h[k] = 0; hu[k] = 0; hv[k] = 0 }
        // Voellmy sürtünmesi: türbülans (hıza bağlı) + Coulomb (durma eşiği); bariyerden geçilmez
        for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
          const k = idx(i, j)
          if (h[k] <= HDEP) { if (h[k] < 0) h[k] = 0; hu[k] = 0; hv[k] = 0; continue }
          if (blocked(k, idx(i + 1, j)) && hu[k] > 0) hu[k] = 0
          if (blocked(k, idx(i - 1, j)) && hu[k] < 0) hu[k] = 0
          if (blocked(k, idx(i, j + 1)) && hv[k] > 0) hv[k] = 0
          if (blocked(k, idx(i, j - 1)) && hv[k] < 0) hv[k] = 0
          const u = hu[k] / h[k], v = hv[k] / h[k], sp = Math.hypot(u, v)
          if (sp < 1e-6) { hu[k] = 0; hv[k] = 0; continue }
          const gx = (base[idx(i + 1, j)] - base[idx(i - 1, j)]) / (2 * st.cell), gy = (base[idx(i, j + 1)] - base[idx(i, j - 1)]) / (2 * st.cell)
          const cosT = 1 / Math.sqrt(1 + gx * gx + gy * gy)
          // durgun kar: üstüne akış gelmiyorsa ve sürükleyen kuvvet durgun sürtünmeyi aşmıyorsa yerinde kalır
          if (spFlux[k] < 0.3 && drive[k] < MU_S * G * cosT) { hu[k] = 0; hv[k] = 0; continue }
          let s1 = sp / (1 + (G * sp * dt) / (XI * h[k]))     // türbülans (yarı örtük)
          s1 = Math.max(0, s1 - MU * G * cosT * dt)           // Coulomb: yavaşsa durur
          const f = s1 / sp
          hu[k] *= f; hv[k] *= f
        }
      }

      function advance(simSeconds: number) {
        let t = 0, guard = 0
        while (t < simSeconds && guard++ < 80) {
          let amax = 1e-3
          for (let k = 0; k < N * N; k++) {
            if (h[k] <= HMIN) continue
            const a = Math.hypot(hu[k], hv[k]) / h[k] + Math.sqrt(G * h[k])
            if (a > amax) amax = a
          }
          // 2B akışta kalınlığın eksiye düşmemesi (kütle korunumu) için CFL ≤ 0.25
          const dt = Math.min(0.25 * st.cell / amax, simSeconds - t, 0.5)
          step(dt); t += dt
        }
      }

      function applyHeatmap() {
        const geo = snowMesh.geometry; const count = N * N
        if (!geo.attributes.color) geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
        const colors = geo.attributes.color
        let top = 0.5
        for (let k = 0; k < count; k++) if (hmax[k] > top) top = hmax[k]
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
          // renk: karın o noktada ulaştığı en yüksek kalınlık (mavi: ince iz → kırmızı: en çok biriken yer)
          const col = momentumToColor(hmax[idx(i, j)], top)
          colors.setXYZ(j * N + i, col.r, col.g, col.b)
        }
        colors.needsUpdate = true
      }

      const raycaster = new THREE.Raycaster(); const mouse = new THREE.Vector2()
      let downX = 0, downY = 0
      renderer.domElement.addEventListener('pointerdown', (e) => { downX = e.clientX; downY = e.clientY })
      renderer.domElement.addEventListener('pointerup', (e) => {
        // sürükleme (kamera döndürme) tıklama sayılmaz
        if (Math.hypot(e.clientX - downX, e.clientY - downY) > 5) return
        const rect = renderer.domElement.getBoundingClientRect()
        mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
        mouse.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        raycaster.setFromCamera(mouse, camera)
        const hits = raycaster.intersectObject(terrain, false); if (!hits.length) return
        const p = hits[0].point
        const ci = clamp(Math.round((p.x + SIZE / 2) / (SIZE / (N - 1))), 1, N - 2)
        const cj = clamp(Math.round((p.z + SIZE / 2) / (SIZE / (N - 1))), 1, N - 2)
        if (barrierModeRef.current) { addBarrier(ci, cj, barrierWRef.current, barrierHRef.current, barrierAngleRef.current); setBarrierMode(false) }
        else addSnowAt(ci, cj, snowAmountRef.current)
      })

      let pd = false, lx = 0, ly = 0
      renderer.domElement.addEventListener('pointerdown', e => { pd = true; lx = e.clientX; ly = e.clientY })
      window.addEventListener('pointerup', () => { pd = false })
      window.addEventListener('pointermove', e => { if (!pd) return; camTheta += (e.clientX - lx) * 0.005; camPhi += (e.clientY - ly) * 0.005; lx = e.clientX; ly = e.clientY; updateCamera() })
      renderer.domElement.addEventListener('wheel', e => { camRadius = clamp(camRadius + e.deltaY * 0.3, 80, 800); updateCamera() })

      let frame = 0, last = performance.now(), peakMom = 0, flowing = false
      function updateChunks(simDt: number) {
        const sY = scale() * VEX * SNOW_VEX, step = SIZE / (N - 1)
        // akan karda yeni topaklar: hızlı ve kalın akışta daha çok (çığın önü yuvarlanan topaklarla görünür)
        if (simDt > 0) {
          for (let t = 0; t < 60; t++) {
            const i = 1 + Math.floor(Math.random() * (N - 2)), j = 1 + Math.floor(Math.random() * (N - 2)), k = idx(i, j)
            if (h[k] <= 0.2) continue
            const sp = Math.hypot(hu[k], hv[k]) / h[k]
            if (sp > 1.5 && Math.random() < Math.min(1, sp / 15)) spawnChunk(i - 0.5 + Math.random(), j - 0.5 + Math.random())
          }
        }
        let shown = 0
        for (let n = 0; n < nP; n++) {
          const i = clamp(Math.round(px[n]), 1, N - 2), j = clamp(Math.round(py[n]), 1, N - 2), k = idx(i, j)
          if (h[k] > HDEP) {
            const u = hu[k] / h[k], v = hv[k] / h[k]
            px[n] = clamp(px[n] + (u * simDt) / st.cell, 1, N - 2)
            py[n] = clamp(py[n] + (v * simDt) / st.cell, 1, N - 2)
            prot[n] += Math.hypot(u, v) * simDt * 0.15          // akarken yuvarlanır
          }
          const k2 = idx(clamp(Math.round(px[n]), 1, N - 2), clamp(Math.round(py[n]), 1, N - 2))
          if (h[k2] < 0.03) continue                            // karın ayrıldığı yerde topak görünmez
          dummy.position.set(px[n] * step - SIZE / 2, worldY(base[k2]) + 0.05 + (0.15 + pz[n] * 0.9) * h[k2] * sY, py[n] * step - SIZE / 2)
          dummy.rotation.set(prot[n], prot[n] * 0.7, 0)
          dummy.scale.setScalar(psz[n])
          dummy.updateMatrix(); chunks.setMatrixAt(shown++, dummy.matrix)
        }
        chunks.count = shown; chunks.instanceMatrix.needsUpdate = true
        chunks.visible = !heatmapModeRef.current
      }

      function animate() {
        if (destroyed) return
        st.animId = requestAnimationFrame(animate)
        const now = performance.now(), frameDt = Math.min(0.05, (now - last) / 1000); last = now
        const simDt = frameDt * speedRef.current                // gerçek zaman × seçilen hız
        if (flowing) {
          advance(simDt)
          // durma ölçütü: toplam momentum tepe değerinin %5'ine inince akış biter
          let mom = 0
          for (let k = 0; k < N * N; k++) if (h[k] > HDEP) mom += Math.hypot(hu[k], hv[k])
          if (mom > peakMom) peakMom = mom
          if (peakMom > 0 && mom < STOP_RATIO * peakMom) { hu.fill(0); hv.fill(0); flowing = false; setStatus('Çığ durdu.') }
        }
        updateChunks(flowing ? simDt : 0)
        drawSnow()
        if (heatmapModeRef.current) applyHeatmap()
        if (flowing && ++frame % 20 === 0) {
          let vol = 0, vmax = 0
          for (let k = 0; k < N * N; k++) if (h[k] > HMIN) { vol += h[k]; if (h[k] > HDEP) { const sp = Math.hypot(hu[k], hv[k]) / h[k]; if (sp > vmax) vmax = sp } }
          if (vol > 0) setStatus(`Kar hacmi ${Math.round(vol * st.cell * st.cell).toLocaleString('tr-TR')} m³ · en yüksek hız ${vmax.toFixed(1)} m/s`)
        }
        renderer.render(scene, camera)
      }
      animate()

      function resetSimulation() {
        h.fill(0); hu.fill(0); hv.fill(0); hmax.fill(0); nP = 0; pNext = 0; flowing = false; peakMom = 0
        Zm.set(base); wall.fill(0)
        clearBarrierMeshes()
        drawTerrain(); drawSnow()
      }

      sceneRef.current = {
        snowMat, applyElevationGrid, loadTerrain, resetSimulation,
        stopFlow: () => { hu.fill(0); hv.fill(0) },
        addSnowAt, addBarrier,
        camGetSet: () => ({ camTheta, camPhi, camRadius, set: (t: number, p: number, r: number) => { camTheta = t; camPhi = p; camRadius = r; updateCamera() } }),
      }

      ;(window as any).__sim = { st, addSnowAt, addBarrier, advance, isFlowing: () => flowing }  // test ve hata ayıklama için

      if (urlLat && urlLon) {
        const la = parseFloat(urlLat), lo = parseFloat(urlLon)
        if (Number.isFinite(la) && Number.isFinite(lo)) {
          setLatVal(String(la)); setLonVal(String(lo))
          loadTerrain(la, lo).catch((e: any) => {
            setStatus('Arazi yuklenemedi - TIF yukleyebilirsiniz.')
            setTifErrorMsg(e?.message || 'Arazi verisi bulunamadi.')
            setShowTifModal(true)
          })
        }
      }

      const obs = new ResizeObserver(() => {
        if (!mountRef.current) return
        camera.aspect = mountRef.current.clientWidth / mountRef.current.clientHeight
        camera.updateProjectionMatrix(); renderer.setSize(mountRef.current.clientWidth, mountRef.current.clientHeight)
      })
      obs.observe(mountRef.current!)
      return () => obs.disconnect()
    }

    init()
    return () => { destroyed = true; if (stateRef.current) cancelAnimationFrame(stateRef.current.animId) }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleLoad = useCallback(async () => {
    console.log('handleLoad clicked', sceneRef.current)
    if (!sceneRef.current) return
    const lat = parseFloat(latVal), lon = parseFloat(lonVal)
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) { setStatus('Gecersiz koordinat.'); return }
    try { await sceneRef.current.loadTerrain(lat, lon) }
    catch (e: any) {
      setStatus('Arazi yuklenemedi - TIF yukleyebilirsiniz.')
      setTifErrorMsg(e?.message || 'Arazi verisi bulunamadi.')
      setShowTifModal(true)
    }
  }, [latVal, lonVal])

  const handleTifLoad = useCallback((grid: Float32Array, n: number, minE: number, maxE: number, cellM: number) => {
    if (!sceneRef.current) return
    sceneRef.current.applyElevationGrid(null, n, minE, maxE, grid, cellM)
    setStatus(`TIF yuklendi. min=${Math.round(minE)}m max=${Math.round(maxE)}m`)
    setShowTifModal(false)
  }, [])

  const handleReset = useCallback(() => {
    if (!sceneRef.current) return
    sceneRef.current.resetSimulation()
    setHeatmapMode(false)
    setBarrierMode(false)
    setStatus('Simülasyon sıfırlandı.')
  }, [])

  const cam = useCallback((action: string) => {
    if (!sceneRef.current) return
    const cs = sceneRef.current.camGetSet()
    const { camTheta, camPhi, camRadius } = cs; const d = 0.12
    const map: Record<string, [number, number, number]> = {
      left: [camTheta - d, camPhi, camRadius], right: [camTheta + d, camPhi, camRadius],
      up:   [camTheta, camPhi - d, camRadius], down:  [camTheta, camPhi + d, camRadius],
      zoomin: [camTheta, camPhi, clamp(camRadius - 30, 80, 800)],
      zoomout:[camTheta, camPhi, clamp(camRadius + 30, 80, 800)],
      top: [camTheta, 0.05, camRadius],
    }
    if (map[action]) cs.set(...map[action])
  }, [])

  const angles = [{ label: '━', deg: 0, title: 'Yatay' }, { label: '┃', deg: 90, title: 'Dikey' }, { label: '╱', deg: 45, title: 'Saga' }, { label: '╲', deg: 135, title: 'Sola' }]

  // Stil sabitleri
  const glassCard: React.CSSProperties = {
    background: 'rgba(0,0,0,0.82)',
    backdropFilter: 'blur(18px)',
    border: '1px solid rgba(229,35,47,0.15)',
    borderRadius: '10px',
    padding: '14px 16px',
    display: 'flex',
    flexDirection: 'column' as const,
    gap: '10px',
  }

  const sectionLabel: React.CSSProperties = {
    fontFamily: bebas,
    fontSize: '0.95rem',
    letterSpacing: '0.25em',
    color: 'rgba(229,35,47,0.75)',
    textTransform: 'uppercase' as const,
  }

  const modeBtn = (active: boolean, accentRgb: string): React.CSSProperties => ({
    padding: '7px 14px',
    borderRadius: '7px',
    cursor: 'pointer',
    fontFamily: bebas,
    fontSize: '0.92rem',
    letterSpacing: '0.18em',
    background: active ? `rgba(${accentRgb},0.2)` : 'rgba(255,255,255,0.04)',
    border: `1px solid ${active ? `rgba(${accentRgb},0.65)` : 'rgba(229,35,47,0.14)'}`,
    color: active ? `rgb(${accentRgb})` : 'rgba(198,198,198,0.75)',
    transition: 'all 0.15s',
  })

  const numInput: React.CSSProperties = {
    width: '58px', padding: '6px 8px', borderRadius: '6px',
    border: '1px solid rgba(229,35,47,0.18)',
    background: 'rgba(0,0,0,0.5)',
    color: 'rgba(228,228,228,0.92)',
    fontSize: '0.8rem', fontFamily: mono, textAlign: 'center' as const,
  }

  // Kamera tuşu — büyütüldü
  const camBtn: React.CSSProperties = {
    width: '52px', height: '52px', borderRadius: '10px',
    border: '1px solid rgba(229,35,47,0.25)',
    background: 'rgba(0,0,0,0.82)',
    color: 'rgba(218,218,218,0.92)',
    cursor: 'pointer', fontSize: '20px', fontWeight: 'bold',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
  }

  return (
    <div style={{ width: '100vw', height: '100vh', background: '#000', overflow: 'hidden', position: 'relative', fontFamily: mono }}>
      <div ref={mountRef} style={{ position: 'absolute', inset: 0, zIndex: 1 }} />

      {showTifModal && <TifModal errorMsg={tifErrorMsg} onClose={() => setShowTifModal(false)} onLoad={handleTifLoad} />}

      {/* ÜST BAR */}
      <PageHeader
        title="Çığ Simülasyonu"
        subtitle="Sol tık: kar ekle · R: sıfırla · Sürükle: kamera"
        onBack={() => router.back()}
        right={
          <>
        <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
          <input value={latVal} onChange={e => setLatVal(e.target.value)} placeholder="Enlem"
            style={{ width: '104px', padding: '6px 10px', borderRadius: '6px', border: '1px solid rgba(229,35,47,0.2)', background: 'rgba(0,0,0,0.55)', color: 'rgba(228,228,228,0.92)', fontSize: '0.78rem', fontFamily: mono }} />
          <input value={lonVal} onChange={e => setLonVal(e.target.value)} placeholder="Boylam"
            style={{ width: '104px', padding: '6px 10px', borderRadius: '6px', border: '1px solid rgba(229,35,47,0.2)', background: 'rgba(0,0,0,0.55)', color: 'rgba(228,228,228,0.92)', fontSize: '0.78rem', fontFamily: mono }} />
          <button onClick={handleLoad} style={{
            padding: '7px 16px', borderRadius: '6px',
            border: '1px solid rgba(229,35,47,0.4)', background: 'rgba(229,35,47,0.1)',
            color: 'rgba(229,35,47,0.95)', cursor: 'pointer',
            fontFamily: bebas, fontSize: '0.95rem', letterSpacing: '0.2em',
          }}>YÜKLE</button>
          <button onClick={() => { setTifErrorMsg('Manuel TIF yükleme.'); setShowTifModal(true) }} style={{
            padding: '7px 14px', borderRadius: '6px',
            border: '1px solid rgba(251,146,60,0.35)', background: 'rgba(251,146,60,0.08)',
            color: 'rgba(251,146,60,0.9)', cursor: 'pointer',
            fontFamily: bebas, fontSize: '0.95rem', letterSpacing: '0.2em',
            display: 'flex', alignItems: 'center', gap: '5px',
          }}>
            <Upload size={13} /> TIF
          </button>
          <button onClick={handleReset} style={{
            padding: '7px 14px', borderRadius: '6px',
            border: '1px solid rgba(239,68,68,0.4)', background: 'rgba(239,68,68,0.1)',
            color: 'rgba(239,68,68,0.9)', cursor: 'pointer',
            fontFamily: bebas, fontSize: '0.95rem', letterSpacing: '0.2em',
            display: 'flex', alignItems: 'center', gap: '5px',
          }}>
            ↺ SIFIRLA
          </button>
        </div>

            <BarDivider />
            <span style={{ ...barStyle.text, maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis' }}>{status}</span>
          </>
        }
      />

      {/* SOL PANEL */}
      <div style={{ position: 'fixed', left: '14px', bottom: '18px', zIndex: 10, display: 'flex', flexDirection: 'column', gap: '8px', userSelect: 'none' }}>

        {/* Görünüm */}
        <div style={glassCard}>
          <p style={sectionLabel}>Görünüm</p>
          <div style={{ display: 'flex', gap: '5px' }}>
            <button style={modeBtn(!heatmapMode, '229,35,47')} onClick={() => setHeatmapMode(false)}>Normal</button>
            <button style={modeBtn(heatmapMode,  '255,107,107')} onClick={() => setHeatmapMode(true)}>Heatmap</button>
          </div>
          <p style={sectionLabel}>Hız</p>
          <div style={{ display: 'flex', gap: '5px' }}>
            {[{ label: '1× gerçek', v: 1 }, { label: '3×', v: 3 }, { label: '10×', v: 10 }].map(({ label: l, v }) => (
              <button key={v} style={modeBtn(speed === v, '229,35,47')} onClick={() => setSpeed(v)}>{l}</button>
            ))}
          </div>
        </div>

        {/* Kar Yükü */}
        <div style={glassCard}>
          <p style={sectionLabel}>Kar Yükü</p>
          <div style={{ display: 'flex', gap: '5px' }}>
            {[{ label: 'Düşük', v: 1 }, { label: 'Orta', v: 2 }, { label: 'Yüksek', v: 4 }].map(({ label: l, v }) => (
              <button key={v} style={modeBtn(snowAmount === v, '229,35,47')} onClick={() => setSnowAmount(v)}>{l}</button>
            ))}
          </div>
        </div>

        {/* Bariyer */}
        <div style={glassCard}>
          <p style={sectionLabel}>Bariyer</p>

          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <span style={{ fontSize: '0.75rem', fontFamily: mono, color: 'rgba(179,179,179,0.7)', letterSpacing: '0.06em' }}>Uzunluk (m)</span>
            <input type="number" min={1} value={barrierW} onChange={e => setBarrierW(Number(e.target.value))} style={numInput} />
            <span style={{ fontSize: '0.75rem', fontFamily: mono, color: 'rgba(179,179,179,0.7)', letterSpacing: '0.06em' }}>Yükseklik (m)</span>
            <input type="number" min={1} value={barrierH} onChange={e => setBarrierH(Number(e.target.value))} style={numInput} />
          </div>

          {/* Açı butonları */}
          <div style={{ display: 'flex', gap: '4px' }}>
            {angles.map(a => (
              <button key={a.deg} title={a.title} onClick={() => setBarrierAngle(a.deg)} style={{
                width: '40px', height: '40px', borderRadius: '7px', cursor: 'pointer',
                fontFamily: mono, fontSize: '16px', fontWeight: 'bold',
                background: barrierAngle === a.deg ? 'rgba(251,146,60,0.2)' : 'rgba(255,255,255,0.04)',
                border: `1px solid ${barrierAngle === a.deg ? 'rgba(251,146,60,0.65)' : 'rgba(229,35,47,0.14)'}`,
                color: barrierAngle === a.deg ? 'rgba(251,146,60,0.95)' : 'rgba(198,198,198,0.6)',
                transition: 'all 0.15s',
              }}>{a.label}</button>
            ))}
          </div>

          {/* Bariyer ekle */}
          <button onClick={() => setBarrierMode((b: boolean) => !b)} style={{
            padding: '8px 14px', borderRadius: '8px', cursor: 'pointer',
            fontFamily: bebas, fontSize: '0.95rem', letterSpacing: '0.2em',
            background: barrierMode ? 'rgba(251,146,60,0.18)' : 'rgba(255,255,255,0.04)',
            border: `1px solid ${barrierMode ? 'rgba(251,146,60,0.6)' : 'rgba(229,35,47,0.14)'}`,
            color: barrierMode ? 'rgba(251,146,60,0.95)' : 'rgba(198,198,198,0.75)',
            transition: 'all 0.15s',
          }}>
            {barrierMode ? '✕  İPTAL' : '+  Bariyer Ekle'}
          </button>
        </div>
      </div>

      {/* KAMERA — büyütülmüş tuşlar */}
      <div style={{ position: 'fixed', right: '18px', top: '50%', transform: 'translateY(-50%)', zIndex: 10, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '5px', userSelect: 'none' }}>
        <div style={{ display: 'flex', gap: '5px' }}>
          <button style={camBtn} onClick={() => cam('left')}>←</button>
          <button style={camBtn} onClick={() => cam('up')}>↑</button>
          <button style={camBtn} onClick={() => cam('right')}>→</button>
        </div>
        <button style={camBtn} onClick={() => cam('down')}>↓</button>
        <div style={{ display: 'flex', gap: '5px', marginTop: '8px' }}>
          <button style={camBtn} onClick={() => cam('zoomin')}>+</button>
          <button style={camBtn} onClick={() => cam('zoomout')}>−</button>
        </div>
        <button style={{ ...camBtn, marginTop: '8px', fontSize: '18px' }} onClick={() => cam('top')}>⊙</button>
      </div>

      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Share+Tech+Mono&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; }
      `}</style>
    </div>
  )
}

export default function SimulationPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <SimulationContent />
    </Suspense>
  )
}