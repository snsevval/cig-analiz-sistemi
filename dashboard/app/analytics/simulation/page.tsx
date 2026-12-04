'use client'

import { TERRAIN_URL } from '@/lib/config'
import { useEffect, useRef, useState, useCallback, Suspense } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { ArrowLeft, Upload, X, FileWarning } from 'lucide-react'

const mono  = "'Share Tech Mono', 'Courier New', monospace"
const bebas = "'Bebas Neue', 'Impact', sans-serif"

const N        = 128
const SIZE     = 200
const dx       = SIZE / (N - 1)
const g        = 9.81
const friction = 0.9
const CFL      = 0.45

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
  onLoad: (grid: Float32Array, n: number, minE: number, maxE: number) => void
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
            const flat = new Float32Array((json.elevation as number[][]).flat())
            onLoad(flat, json.n, json.min, json.max)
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
      onLoad(grid, N, minE, maxE)
    } catch (e: any) {
      setParseErr(e.message || 'Dosya okunamadi.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 100, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(0,0,0,0.75)', backdropFilter: 'blur(6px)' }}>
      <div style={{ width: '100%', maxWidth: '460px', margin: '1rem', background: 'rgba(0,0,0,0.92)', backdropFilter: 'blur(24px)', border: '1px solid rgba(100,180,220,0.15)', borderRadius: '12px', padding: '1.75rem', fontFamily: mono, position: 'relative' }}>
        <button onClick={onClose} style={{ position: 'absolute', top: '12px', right: '12px', background: 'none', border: 'none', cursor: 'pointer', color: 'rgba(100,180,220,0.4)' }}><X size={18} /></button>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '1rem' }}>
          <FileWarning size={20} style={{ color: 'rgba(251,146,60,0.85)', flexShrink: 0 }} />
          <div>
            <p style={{ fontFamily: bebas, fontSize: '1.1rem', letterSpacing: '0.22em', color: 'rgba(251,146,60,0.9)', textTransform: 'uppercase' }}>Arazi Bulunamadi</p>
            <p style={{ fontFamily: mono, fontSize: '0.68rem', color: 'rgba(120,160,200,0.55)', marginTop: '2px', letterSpacing: '0.06em' }}>{errorMsg}</p>
          </div>
        </div>
        <p style={{ fontSize: '0.75rem', color: 'rgba(180,210,230,0.75)', marginBottom: '1.1rem', lineHeight: 1.7, letterSpacing: '0.04em' }}>
          Bu koordinat icin DEM verisi bulunamadi. GeoTIFF (.tif) dosyanizi yukleyerek simulasyona devam edebilirsiniz.
        </p>
        <div
          onDragOver={e => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={e => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files[0]; if (f) processFile(f) }}
          onClick={() => fileRef.current?.click()}
          style={{ border: `1px dashed ${dragging ? 'rgba(34,211,238,0.6)' : 'rgba(100,180,220,0.2)'}`, borderRadius: '8px', padding: '1.5rem', textAlign: 'center', cursor: 'pointer', background: dragging ? 'rgba(34,211,238,0.04)' : 'rgba(255,255,255,0.02)', transition: 'all 0.2s' }}
        >
          <Upload size={24} style={{ color: 'rgba(34,211,238,0.55)', margin: '0 auto 0.6rem', display: 'block' }} />
          {loading
            ? <p style={{ fontFamily: bebas, fontSize: '1rem', letterSpacing: '0.2em', color: 'rgba(34,211,238,0.7)' }}>ISLENIYOR...</p>
            : fileName
              ? <p style={{ fontSize: '0.8rem', color: 'rgba(34,211,238,0.85)', letterSpacing: '0.06em' }}>{fileName}</p>
              : <>
                  <p style={{ fontSize: '0.78rem', color: 'rgba(180,210,230,0.65)', letterSpacing: '0.05em' }}>.tif / .tiff dosyasini surekle birak</p>
                  <p style={{ fontSize: '0.68rem', color: 'rgba(100,150,180,0.45)', marginTop: '4px' }}>veya tikla</p>
                </>
          }
        </div>
        <input ref={fileRef} type="file" accept=".tif,.tiff" style={{ display: 'none' }} onChange={e => { const f = e.target.files?.[0]; if (f) processFile(f) }} />
        {parseErr && <p style={{ fontSize: '0.72rem', color: 'rgba(239,68,68,0.85)', marginTop: '0.75rem', textAlign: 'center', letterSpacing: '0.05em' }}>- {parseErr}</p>}
        <p style={{ fontSize: '0.63rem', color: 'rgba(100,140,170,0.4)', marginTop: '1rem', textAlign: 'center', lineHeight: 1.6, letterSpacing: '0.04em' }}>SRTM, ASTER veya herhangi bir yukseklik GeoTIFF dosyasi desteklenir.</p>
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
  const stateRef = useRef<{ Z: Float32Array; h: Float32Array; u: Float32Array; v: Float32Array; h2: Float32Array; animId: number } | null>(null)

  const [status,       setStatus]       = useState('Hazir')
  const [heatmapMode,  setHeatmapMode]  = useState(false)
  const [barrierMode,  setBarrierMode]  = useState(false)
  const [snowAmount,   setSnowAmount]   = useState(8.0)
  const [barrierW,     setBarrierW]     = useState(10)
  const [barrierH,     setBarrierH]     = useState(5)
  const [barrierAngle, setBarrierAngle] = useState(0)
  const [latVal,       setLatVal]       = useState(urlLat || '38.129')
  const [lonVal,       setLonVal]       = useState(urlLon || '42.808')
  const [showTifModal, setShowTifModal] = useState(false)
  const [tifErrorMsg,  setTifErrorMsg]  = useState('')

  const heatmapModeRef  = useRef(false)
  const barrierModeRef  = useRef(false)
  const snowAmountRef   = useRef(8.0)
  const barrierWRef     = useRef(10)
  const barrierHRef     = useRef(5)
  const barrierAngleRef = useRef(0)

  useEffect(() => { heatmapModeRef.current  = heatmapMode  }, [heatmapMode])
  useEffect(() => { barrierModeRef.current  = barrierMode  }, [barrierMode])
  useEffect(() => { snowAmountRef.current   = snowAmount   }, [snowAmount])
  useEffect(() => { barrierWRef.current     = barrierW     }, [barrierW])
  useEffect(() => { barrierHRef.current     = barrierH     }, [barrierH])
  useEffect(() => { barrierAngleRef.current = barrierAngle }, [barrierAngle])

  useEffect(() => {
    if (!sceneRef.current) return
    const { snowMat } = sceneRef.current
    snowMat.vertexColors = heatmapMode
    snowMat.color.set(heatmapMode ? 0xffffff : 0xdde6ff)
    snowMat.needsUpdate = true
  }, [heatmapMode])

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === 'r' && stateRef.current) { stateRef.current.u.fill(0); stateRef.current.v.fill(0) }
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
      const Z = new Float32Array(N * N), h = new Float32Array(N * N)
      const u = new Float32Array(N * N), v = new Float32Array(N * N), h2 = new Float32Array(N * N)
      stateRef.current = { Z, h, u, v, h2, animId: 0 }

      const scene    = new THREE.Scene()
      const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 2000)
      const renderer = new THREE.WebGLRenderer({ antialias: true })
      renderer.setSize(window.innerWidth, window.innerHeight)
      mountRef.current!.appendChild(renderer.domElement)

      scene.add(new THREE.AmbientLight(0xffffff, 0.25))
      const dir = new THREE.DirectionalLight(0xffffff, 0.8); dir.position.set(200, 300, 100); scene.add(dir)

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
      const terrain = new THREE.Mesh(gridGeo.clone(), new THREE.MeshStandardMaterial({ color: 0x2b3a55, roughness: 1.0, metalness: 0.0 }))
      scene.add(terrain)
      const barrierMeshes: any[] = []
      const baseZ = new Float32Array(N * N) // arazi yüklendikten sonra snapshot alınacak
      const snowMat  = new THREE.MeshStandardMaterial({ color: 0xdde6ff, roughness: 0.9, metalness: 0.0, transparent: true, opacity: 0.95, vertexColors: false })
      const snowMesh = new THREE.Mesh(gridGeo.clone(), snowMat); snowMesh.position.y = 0.3; scene.add(snowMesh)

      function applyHeights(mesh: any, base: Float32Array, add: Float32Array | null) {
        const pos = mesh.geometry.attributes.position
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) pos.setY(j * N + i, base[idx(i, j)] + (add ? add[idx(i, j)] : 0))
        pos.needsUpdate = true; mesh.geometry.computeVertexNormals()
      }
      applyHeights(terrain, Z, null); applyHeights(snowMesh, Z, h)

      function applyElevationGrid(elev2D: number[][] | null, n2: number, minE: number, maxE: number, flatGrid?: Float32Array) {
        console.log('applyElevationGrid cagirildi', n2, minE, maxE)
        const st = stateRef.current!; const range = Math.max(1e-6, maxE - minE); st.Z.fill(0)
        if (flatGrid) {
          for (let j = 0; j < N; j++) for (let i = 0; i < N; i++)
            st.Z[idx(i, j)] = ((flatGrid[idx(i, j)] - minE) / range) * 80 * 1.2
        } else if (elev2D) {
          const off = Math.floor((N - n2) / 2)
          for (let j = 0; j < n2; j++) for (let i = 0; i < n2; i++) {
            const ii = i + off, jj = j + off
            if (ii >= 0 && ii < N && jj >= 0 && jj < N)
              st.Z[idx(ii, jj)] = ((elev2D[j][i] - minE) / range) * 80 * 1.2
          }
        }
        applyHeights(terrain, st.Z, null); applyHeights(snowMesh, st.Z, st.h)
        baseZ.set(st.Z) // TIF arazi snapshot
        console.log('Z sample:', st.Z[1000], st.Z[5000], st.Z[8000])
      }

      async function loadTerrain(lat: number, lon: number) {
        console.log('loadTerrain cagirildi', lat, lon)
        const st = stateRef.current!; st.h.fill(0); st.u.fill(0); st.v.fill(0)
        setStatus('Arazi yukleniyor...')
        const res = await fetch(`${TERRAIN_URL}/terrain?lat=${lat}&lon=${lon}&n=${N}`)
        if (!res.ok) throw new Error(`Backend yanit vermedi (${res.status})`)
        const json = await res.json()
        if (json.error) throw new Error(json.error)
        applyElevationGrid(json.elevation, json.n, json.min ?? 0, json.max ?? 1)
        baseZ.set(stateRef.current!.Z) // arazi snapshot
        setStatus(`Arazi yuklendi. min=${Math.round(json.min)}m max=${Math.round(json.max)}m`)
      }

      function addBarrier(ci: number, cj: number, wM: number, hM: number, angleDeg: number) {
        const wC = Math.max(1, Math.round(wM / dx)), hC = Math.max(1, Math.round(hM / dx))
        const BH = 40, ar = (angleDeg * Math.PI) / 180
        const cos = Math.cos(ar), sin2 = Math.sin(ar); const st = stateRef.current!
        for (let dj = -Math.floor(hC / 2); dj <= Math.floor(hC / 2); dj++)
          for (let di = -Math.floor(wC / 2); di <= Math.floor(wC / 2); di++)
            st.Z[idx(clamp(ci + Math.round(di * cos - dj * sin2), 1, N - 2), clamp(cj + Math.round(di * sin2 + dj * cos), 1, N - 2))] += BH
        const box = new THREE.Mesh(new THREE.BoxGeometry(wC * dx, BH, hC * dx), new THREE.MeshStandardMaterial({ color: 0xe8c87a, roughness: 0.7, metalness: 0.1 }))
        box.position.set((ci / (N - 1)) * SIZE - SIZE / 2, st.Z[idx(ci, cj)] - BH / 2, (cj / (N - 1)) * SIZE - SIZE / 2)
        box.rotation.y = -ar; scene.add(box); barrierMeshes.push(box)
        applyHeights(terrain, st.Z, null); applyHeights(snowMesh, st.Z, st.h)
      }

      function addSnowAt(i0: number, j0: number, amount: number) {
        const r = 5; const st = stateRef.current!
        for (let dj = -r; dj <= r; dj++) for (let di = -r; di <= r; di++) {
          const i = i0 + di, j = j0 + dj
          if (i < 1 || i > N - 2 || j < 1 || j > N - 2) continue
          st.h[idx(i, j)] += amount * Math.exp(-(di * di + dj * dj) / (2 * (r * 0.6) ** 2))
        }
      }

      function step() {
        const st = stateRef.current!
        let maxSpeed = 1e-6
        for (let k = 0; k < N * N; k++) { const s = Math.sqrt(st.u[k] ** 2 + st.v[k] ** 2); if (s > maxSpeed) maxSpeed = s }
        const dt = Math.min(CFL * dx / maxSpeed, 0.05)
        for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
          const k = idx(i, j)
          st.u[k] += dt * (-g * (st.Z[idx(i + 1, j)] - st.Z[idx(i - 1, j)]) / (2 * dx) - friction * st.u[k])
          st.v[k] += dt * (-g * (st.Z[idx(i, j + 1)] - st.Z[idx(i, j - 1)]) / (2 * dx) - friction * st.v[k])
        }
        for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
          const k = idx(i, j)
          let hn = sampleBilinear(st.h, i - (safe(st.u[k]) * dt) / dx, j - (safe(st.v[k]) * dt) / dx) * 0.999
          st.h2[k] = (!Number.isFinite(hn) || hn < 0) ? 0 : Math.min(hn, 50)
        }
        for (let i = 0; i < N; i++) { st.h2[idx(i, 0)] = 0; st.h2[idx(i, N - 1)] = 0; st.h2[idx(0, i)] = 0; st.h2[idx(N - 1, i)] = 0 }
        const tmp = st.h; st.h = st.h2; (st as any).h2 = tmp
      }

      function applyHeatmap() {
        const geo = snowMesh.geometry; const count = N * N; const st = stateRef.current!
        if (!geo.attributes.color) geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
        const colors = geo.attributes.color; let maxM = 0.001
        for (let k = 0; k < count; k++) { const m = st.h[k] * Math.sqrt(st.u[k] ** 2 + st.v[k] ** 2); if (m > maxM) maxM = m }
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
          const k = idx(i, j); const c = momentumToColor(st.h[k] * Math.sqrt(st.u[k] ** 2 + st.v[k] ** 2), maxM)
          colors.setXYZ(j * N + i, c.r, c.g, c.b)
        }
        colors.needsUpdate = true
      }

      const raycaster = new THREE.Raycaster(); const mouse = new THREE.Vector2()
      renderer.domElement.addEventListener('pointerdown', (e) => {
        if ((e.target as HTMLElement).tagName === 'BUTTON' || (e.target as HTMLElement).tagName === 'INPUT') return
        const rect = renderer.domElement.getBoundingClientRect()
        mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
        mouse.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        raycaster.setFromCamera(mouse, camera)
        const hits = raycaster.intersectObject(terrain, false); if (!hits.length) return
        const p = hits[0].point
        const ci = clamp(Math.round((p.x + SIZE / 2) / dx), 1, N - 2)
        const cj = clamp(Math.round((p.z + SIZE / 2) / dx), 1, N - 2)
        if (barrierModeRef.current) { addBarrier(ci, cj, barrierWRef.current, barrierHRef.current, barrierAngleRef.current); setBarrierMode(false) }
        else addSnowAt(ci, cj, snowAmountRef.current)
      })

      let pd = false, lx = 0, ly = 0
      renderer.domElement.addEventListener('pointerdown', e => { pd = true; lx = e.clientX; ly = e.clientY })
      window.addEventListener('pointerup', () => { pd = false })
      window.addEventListener('pointermove', e => { if (!pd) return; camTheta += (e.clientX - lx) * 0.005; camPhi += (e.clientY - ly) * 0.005; lx = e.clientX; ly = e.clientY; updateCamera() })
      renderer.domElement.addEventListener('wheel', e => { camRadius = clamp(camRadius + e.deltaY * 0.3, 80, 800); updateCamera() })

      function animate() {
        if (destroyed) return
        stateRef.current!.animId = requestAnimationFrame(animate)
        step(); applyHeights(snowMesh, stateRef.current!.Z, stateRef.current!.h)
        if (heatmapModeRef.current) applyHeatmap()
        renderer.render(scene, camera)
      }
      animate()

      function resetSimulation() {
        const st = stateRef.current!
        // Kar ve hız sıfırla
        st.h.fill(0); st.u.fill(0); st.v.fill(0); st.h2.fill(0)
        // Z'yi arazi snapshot'una döndür
        st.Z.set(baseZ)
        // Bariyer mesh'lerini sahneden kaldır
        for (const mesh of barrierMeshes) { scene.remove(mesh); mesh.geometry.dispose() }
        barrierMeshes.length = 0
        // Görünümü güncelle
        applyHeights(terrain, st.Z, null); applyHeights(snowMesh, st.Z, st.h)
      }

      sceneRef.current = {
        snowMat, applyElevationGrid, loadTerrain, resetSimulation,
        camGetSet: () => ({ camTheta, camPhi, camRadius, set: (t: number, p: number, r: number) => { camTheta = t; camPhi = p; camRadius = r; updateCamera() } }),
      }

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
    console.log('useEffect calistirildi, mountRef:', mountRef.current)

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

  const handleTifLoad = useCallback((grid: Float32Array, n: number, minE: number, maxE: number) => {
    if (!sceneRef.current) return
    sceneRef.current.applyElevationGrid(null, n, minE, maxE, grid)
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
    border: '1px solid rgba(100,180,220,0.15)',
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
    color: 'rgba(100,180,220,0.75)',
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
    border: `1px solid ${active ? `rgba(${accentRgb},0.65)` : 'rgba(100,180,220,0.14)'}`,
    color: active ? `rgb(${accentRgb})` : 'rgba(160,200,220,0.75)',
    transition: 'all 0.15s',
  })

  const numInput: React.CSSProperties = {
    width: '58px', padding: '6px 8px', borderRadius: '6px',
    border: '1px solid rgba(100,180,220,0.18)',
    background: 'rgba(0,0,0,0.5)',
    color: 'rgba(200,225,245,0.92)',
    fontSize: '0.8rem', fontFamily: mono, textAlign: 'center' as const,
  }

  // Kamera tuşu — büyütüldü
  const camBtn: React.CSSProperties = {
    width: '52px', height: '52px', borderRadius: '10px',
    border: '1px solid rgba(100,180,220,0.25)',
    background: 'rgba(0,0,0,0.82)',
    color: 'rgba(180,220,240,0.92)',
    cursor: 'pointer', fontSize: '20px', fontWeight: 'bold',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
  }

  return (
    <div style={{ width: '100vw', height: '100vh', background: '#000', overflow: 'hidden', position: 'relative', fontFamily: mono }}>
      <div ref={mountRef} style={{ position: 'absolute', inset: 0, zIndex: 1 }} />

      {showTifModal && <TifModal errorMsg={tifErrorMsg} onClose={() => setShowTifModal(false)} onLoad={handleTifLoad} />}

      {/* HEADER */}
      <div style={{
        position: 'fixed', top: 0, left: 0, right: 0, zIndex: 10,
        height: '58px',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 1.25rem',
        background: 'rgba(0,0,0,0.88)',
        backdropFilter: 'blur(20px)',
        borderBottom: '1px solid rgba(100,180,220,0.12)',
      }}>
        {/* Sol */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <button onClick={() => router.back()} style={{
            display: 'flex', alignItems: 'center', gap: '5px',
            background: 'none', border: '1px solid rgba(100,180,220,0.22)',
            borderRadius: '6px', padding: '6px 12px', cursor: 'pointer',
            color: 'rgba(100,180,220,0.75)',
            fontFamily: bebas, fontSize: '0.88rem', letterSpacing: '0.18em',
          }}>
            <ArrowLeft size={13} /> GERİ
          </button>

          <div style={{ width: '1px', height: '22px', background: 'rgba(100,180,220,0.12)' }} />

          {/* Dağ logosu */}
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
            <path d="M2 20 L8 8 L12 14 L16 6 L22 20 Z" fill="rgba(100,180,220,0.18)" stroke="rgba(100,180,220,0.45)" strokeWidth="1.2" strokeLinejoin="round" />
            <path d="M12 14 L16 6 L22 20" fill="rgba(34,211,238,0.08)" stroke="rgba(34,211,238,0.35)" strokeWidth="1" strokeLinejoin="round" />
          </svg>

          <div>
            <p style={{ fontFamily: bebas, fontSize: '1.2rem', letterSpacing: '0.28em', color: 'rgba(200,225,245,0.95)', textTransform: 'uppercase', lineHeight: 1 }}>Çığ Simülasyonu</p>
            <p style={{ fontFamily: mono, fontSize: '0.62rem', color: 'rgba(100,150,180,0.55)', letterSpacing: '0.08em', marginTop: '2px' }}>Sol tık: kar ekle · R: sıfırla · Sürükle: kamera</p>
          </div>
        </div>

        {/* Orta — koordinat */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
          <input value={latVal} onChange={e => setLatVal(e.target.value)} placeholder="Enlem"
            style={{ width: '104px', padding: '6px 10px', borderRadius: '6px', border: '1px solid rgba(100,180,220,0.2)', background: 'rgba(0,0,0,0.55)', color: 'rgba(200,225,245,0.92)', fontSize: '0.78rem', fontFamily: mono }} />
          <input value={lonVal} onChange={e => setLonVal(e.target.value)} placeholder="Boylam"
            style={{ width: '104px', padding: '6px 10px', borderRadius: '6px', border: '1px solid rgba(100,180,220,0.2)', background: 'rgba(0,0,0,0.55)', color: 'rgba(200,225,245,0.92)', fontSize: '0.78rem', fontFamily: mono }} />
          <button onClick={handleLoad} style={{
            padding: '7px 16px', borderRadius: '6px',
            border: '1px solid rgba(34,211,238,0.4)', background: 'rgba(34,211,238,0.1)',
            color: 'rgba(34,211,238,0.95)', cursor: 'pointer',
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

        {/* Sağ — durum */}
        <div style={{ fontFamily: mono, fontSize: '0.72rem', color: 'rgba(130,170,200,0.65)', maxWidth: '280px', textAlign: 'right', letterSpacing: '0.05em' }}>
          {status}
        </div>
      </div>

      {/* SOL PANEL */}
      <div style={{ position: 'fixed', left: '14px', bottom: '18px', zIndex: 10, display: 'flex', flexDirection: 'column', gap: '8px', userSelect: 'none' }}>

        {/* Görünüm */}
        <div style={glassCard}>
          <p style={sectionLabel}>Görünüm</p>
          <div style={{ display: 'flex', gap: '5px' }}>
            <button style={modeBtn(!heatmapMode, '126,184,255')} onClick={() => setHeatmapMode(false)}>Normal</button>
            <button style={modeBtn(heatmapMode,  '255,107,107')} onClick={() => setHeatmapMode(true)}>Heatmap</button>
          </div>
        </div>

        {/* Kar Yükü */}
        <div style={glassCard}>
          <p style={sectionLabel}>Kar Yükü</p>
          <div style={{ display: 'flex', gap: '5px' }}>
            {[{ label: 'Düşük', v: 8 }, { label: 'Orta', v: 18 }, { label: 'Yüksek', v: 40 }].map(({ label: l, v }) => (
              <button key={v} style={modeBtn(snowAmount === v, '126,184,255')} onClick={() => setSnowAmount(v)}>{l}</button>
            ))}
          </div>
        </div>

        {/* Bariyer */}
        <div style={glassCard}>
          <p style={sectionLabel}>Bariyer</p>

          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <span style={{ fontSize: '0.75rem', fontFamily: mono, color: 'rgba(140,180,210,0.7)', letterSpacing: '0.06em' }}>En (m)</span>
            <input type="number" min={1} value={barrierW} onChange={e => setBarrierW(Number(e.target.value))} style={numInput} />
            <span style={{ fontSize: '0.75rem', fontFamily: mono, color: 'rgba(140,180,210,0.7)', letterSpacing: '0.06em' }}>Boy (m)</span>
            <input type="number" min={1} value={barrierH} onChange={e => setBarrierH(Number(e.target.value))} style={numInput} />
          </div>

          {/* Açı butonları */}
          <div style={{ display: 'flex', gap: '4px' }}>
            {angles.map(a => (
              <button key={a.deg} title={a.title} onClick={() => setBarrierAngle(a.deg)} style={{
                width: '40px', height: '40px', borderRadius: '7px', cursor: 'pointer',
                fontFamily: mono, fontSize: '16px', fontWeight: 'bold',
                background: barrierAngle === a.deg ? 'rgba(251,146,60,0.2)' : 'rgba(255,255,255,0.04)',
                border: `1px solid ${barrierAngle === a.deg ? 'rgba(251,146,60,0.65)' : 'rgba(100,180,220,0.14)'}`,
                color: barrierAngle === a.deg ? 'rgba(251,146,60,0.95)' : 'rgba(160,200,220,0.6)',
                transition: 'all 0.15s',
              }}>{a.label}</button>
            ))}
          </div>

          {/* Bariyer ekle */}
          <button onClick={() => setBarrierMode((b: boolean) => !b)} style={{
            padding: '8px 14px', borderRadius: '8px', cursor: 'pointer',
            fontFamily: bebas, fontSize: '0.95rem', letterSpacing: '0.2em',
            background: barrierMode ? 'rgba(251,146,60,0.18)' : 'rgba(255,255,255,0.04)',
            border: `1px solid ${barrierMode ? 'rgba(251,146,60,0.6)' : 'rgba(100,180,220,0.14)'}`,
            color: barrierMode ? 'rgba(251,146,60,0.95)' : 'rgba(160,200,220,0.75)',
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
    <Suspense fallback={
      <div style={{ minHeight: '100vh', background: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ fontFamily: bebas, fontSize: '1.1rem', letterSpacing: '0.3em', color: 'rgba(100,150,180,0.6)' }}>YÜKLENİYOR...</p>
      </div>
    }>
      <SimulationContent />
    </Suspense>
  )
}