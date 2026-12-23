'use client';

import React, { useRef, useState } from 'react'
import dynamic from 'next/dynamic'
import { useRouter } from 'next/navigation'
import { PageHeader, BAR_HEIGHT } from '@/components/theme/RedTheme'
import { Mountain, Maximize2, Info } from 'lucide-react'
import { loadTerrain, aspectName } from '@/lib/terrainRgb'

const MapComponent = dynamic(() => import('@/components/TerrainAnalysisMap'), {
  ssr: false
})
const StationTerrain3D = dynamic(
  () => import('@/components/StationTerrain3D'),
  { ssr: false }
)

// Tarama alanı: seçilen noktanın çevresinde HALF_KM yarı genişlikte kare
const HALF_KM = 10
const GRID_N = 41      // tepe araması için örnek ağı (41 x 41)
const RASTER_N = 180   // haritadaki renkli katman çözünürlüğü
const PEAK_GAP_KM = 2  // tepeler arası en az mesafe

interface GridPoint {
  lat: number
  lon: number
  elevation: number
}

export interface ScanOverlay {
  bounds: [[number, number], [number, number]] // [[güney, batı], [kuzey, doğu]]
  imageUrl: string
  minElev: number
  maxElev: number
}

interface AnalysisResult {
  centerLat: number
  centerLon: number
  elevation: number
  centerSlope: number
  centerAspect: number
  avgSlope: number
  highestPeaks: Array<{
    lat: number
    lon: number
    elevation: number
    slope: number
    rank: number
  }>
  elevationGrid: GridPoint[]
  scan: ScanOverlay
}

// Yükseklik renk rampası (alçak → yüksek)
const RAMP: [number, [number, number, number]][] = [
  [0.0, [37, 99, 235]],
  [0.3, [34, 197, 94]],
  [0.55, [250, 204, 21]],
  [0.8, [249, 115, 22]],
  [1.0, [220, 38, 38]],
]
function rampColor(t: number): [number, number, number] {
  for (let i = 1; i < RAMP.length; i++) {
    const [t1, c1] = RAMP[i]
    const [t0, c0] = RAMP[i - 1]
    if (t <= t1) {
      const k = (t - t0) / (t1 - t0 || 1)
      return [0, 1, 2].map(j => c0[j] + (c1[j] - c0[j]) * k) as [number, number, number]
    }
  }
  return RAMP[RAMP.length - 1][1]
}

function buildOverlay(
  elev: (lat: number, lon: number) => number,
  s: number, w: number, n: number, e: number,
): ScanOverlay {
  const N = RASTER_N
  const z = new Float32Array(N * N)
  let min = Infinity, max = -Infinity
  for (let r = 0; r < N; r++) {
    const lat = n - ((r + 0.5) / N) * (n - s)
    for (let c = 0; c < N; c++) {
      const lon = w + ((c + 0.5) / N) * (e - w)
      const v = elev(lat, lon)
      z[r * N + c] = v
      if (isFinite(v)) { if (v < min) min = v; if (v > max) max = v }
    }
  }
  // gölgelendirme için hücre boyu (metre)
  const cellX = ((e - w) / N) * 111320 * Math.cos((((n + s) / 2) * Math.PI) / 180)
  const cellY = ((n - s) / N) * 111320
  const canvas = document.createElement('canvas')
  canvas.width = N
  canvas.height = N
  const ctx = canvas.getContext('2d')!
  const img = ctx.createImageData(N, N)
  const at = (r: number, c: number) => z[Math.min(N - 1, Math.max(0, r)) * N + Math.min(N - 1, Math.max(0, c))]
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      const v = z[r * N + c]
      const t = (v - min) / ((max - min) || 1)
      const [R, G, B] = rampColor(Math.max(0, Math.min(1, t)))
      // kuzeybatıdan ışık
      const dzdx = (at(r, c + 1) - at(r, c - 1)) / (2 * cellX)
      const dzdy = (at(r - 1, c) - at(r + 1, c)) / (2 * cellY)
      const nx = -dzdx, ny = -dzdy, nz = 1
      const len = Math.hypot(nx, ny, nz)
      const shade = Math.max(0, (nx * -0.5 + ny * 0.5 + nz * 0.707) / len)
      const k = 0.55 + 0.6 * shade
      const i = (r * N + c) * 4
      img.data[i] = Math.min(255, R * k)
      img.data[i + 1] = Math.min(255, G * k)
      img.data[i + 2] = Math.min(255, B * k)
      img.data[i + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  return {
    bounds: [[s, w], [n, e]],
    imageUrl: canvas.toDataURL('image/png'),
    minElev: Math.round(min),
    maxElev: Math.round(max),
  }
}

export default function StationPlannerPage() {
  const router = useRouter()
  const [selectedPoint, setSelectedPoint] = useState<{ lat: number; lon: number } | null>(null)
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null)
  const [viewMode, setViewMode] = useState<'map' | 'split' | '3d'>('map')
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const requestRef = useRef(0)

  const handleMapClick = async (lat: number, lon: number) => {
    const req = ++requestRef.current
    setSelectedPoint({ lat, lon })
    setIsAnalyzing(true)
    setError(null)

    try {
      const dLat = HALF_KM / 111.32
      const dLon = HALF_KM / (111.32 * Math.cos((lat * Math.PI) / 180))
      const s = lat - dLat, n = lat + dLat, w = lon - dLon, e = lon + dLon

      const terrain = await loadTerrain(s, w, n, e)
      if (req !== requestRef.current) return // bu arada başka nokta seçildi

      // Örnek ağı
      const allPoints: GridPoint[] = []
      for (let i = 0; i < GRID_N; i++) {
        for (let j = 0; j < GRID_N; j++) {
          const pLat = s + (i / (GRID_N - 1)) * (n - s)
          const pLon = w + (j / (GRID_N - 1)) * (e - w)
          const elevation = terrain.elevation(pLat, pLon)
          if (isFinite(elevation)) allPoints.push({ lat: pLat, lon: pLon, elevation: Math.round(elevation) })
        }
      }
      if (!allPoints.length) throw new Error('Bu bölge için yükseklik verisi yok')

      // En yüksek 5 tepe (birbirine en az PEAK_GAP_KM uzak)
      const kmBetween = (a: GridPoint, b: GridPoint) =>
        Math.hypot((a.lat - b.lat) * 111.32, (a.lon - b.lon) * 111.32 * Math.cos((lat * Math.PI) / 180))
      const peaks: GridPoint[] = []
      for (const p of [...allPoints].sort((a, b) => b.elevation - a.elevation)) {
        if (peaks.every(q => kmBetween(p, q) >= PEAK_GAP_KM)) peaks.push(p)
        if (peaks.length === 5) break
      }
      const top5Peaks = peaks.map((p, idx) => ({
        ...p,
        slope: Math.round(terrain.slopeAspect(p.lat, p.lon).slope),
        rank: idx + 1,
      }))

      let slopeSum = 0, slopeCount = 0
      for (const p of allPoints) {
        const sl = terrain.slopeAspect(p.lat, p.lon).slope
        if (isFinite(sl)) { slopeSum += sl; slopeCount++ }
      }
      const center = terrain.slopeAspect(lat, lon)

      const scan = buildOverlay(terrain.elevation, s, w, n, e)

      setAnalysisResult({
        centerLat: lat,
        centerLon: lon,
        elevation: Math.round(terrain.elevation(lat, lon)),
        centerSlope: center.slope,
        centerAspect: center.aspect,
        avgSlope: slopeCount ? slopeSum / slopeCount : NaN,
        highestPeaks: top5Peaks,
        elevationGrid: allPoints,
        scan,
      })
      if (viewMode === 'map' && !analysisResult) setViewMode('split')
    } catch (err: any) {
      console.error('❌ Arazi verisi hatası:', err)
      if (req === requestRef.current) setError(err?.message || 'Arazi verisi alınamadı')
    } finally {
      if (req === requestRef.current) setIsAnalyzing(false)
    }
  }

  const modeBtn = (active: boolean) =>
    `px-4 py-2 text-sm rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed ${
      active ? 'bg-primary-500 text-white' : 'bg-dark-200 text-gray-400 hover:bg-dark-300'
    }`

  const statusCard = (isAnalyzing || error) && (
    <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-[900] glass-card px-4 py-3 rounded-xl">
      {isAnalyzing ? (
        <div className="flex items-center gap-3">
          <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-primary-500"></div>
          <p className="text-sm text-gray-200">Arazi taranıyor…</p>
        </div>
      ) : (
        <p className="text-sm text-red-400">Arazi verisi alınamadı: {error}</p>
      )}
    </div>
  )

  return (
    <div className="h-screen flex flex-col bg-dark-300">
      {/* Header */}
      <PageHeader
        title="İstasyon Planlayıcı"
        subtitle="Arazi analizi ve uygun istasyon yeri bulma"
        onBack={() => router.back()}
        right={
        <div className="flex gap-2">
          <button onClick={() => setViewMode('map')} className={modeBtn(viewMode === 'map')}>
            Harita
          </button>
          <button
            onClick={() => setViewMode('split')}
            disabled={!analysisResult}
            className={modeBtn(viewMode === 'split')}
          >
            Yan yana
          </button>
          <button
            onClick={() => setViewMode('3d')}
            disabled={!analysisResult}
            className={modeBtn(viewMode === '3d')}
          >
            <Maximize2 size={16} className="inline mr-2" />
            Tam ekran 3D
          </button>
        </div>
        }
      />
      <div style={{ height: BAR_HEIGHT, flexShrink: 0 }} />

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Map Only Mode */}
        {viewMode === 'map' && (
          <div className="w-full h-full relative" suppressHydrationWarning>
            {!selectedPoint && (
              <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-[900] pointer-events-none">
                <div className="glass-card p-6 rounded-xl text-center">
                  <Mountain className="text-primary-400 mx-auto mb-3" size={48} />
                  <h3 className="text-lg font-semibold text-gray-200 mb-2">Analiz noktası seç</h3>
                  <p className="text-sm text-gray-400 max-w-sm">
                    Arazisini incelemek istediğin yere haritada tıkla
                  </p>
                </div>
              </div>
            )}

            {analysisResult && (
              <div className="absolute top-4 left-14 z-[900] glass-card p-4 rounded-xl w-72">
                <div className="flex items-center gap-2 mb-3">
                  <Info className="text-primary-400" size={18} />
                  <h3 className="font-semibold text-gray-200">Analiz sonucu</h3>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Nokta</span>
                    <span className="text-gray-200 font-mono text-xs">
                      {analysisResult.centerLat.toFixed(4)}°, {analysisResult.centerLon.toFixed(4)}°
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Yükseklik</span>
                    <span className="text-gray-200 font-semibold">{analysisResult.elevation} m</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Eğim / bakı</span>
                    <span className="text-gray-200 font-semibold">
                      {isFinite(analysisResult.centerSlope) ? `${analysisResult.centerSlope.toFixed(0)}°` : '—'} · {aspectName(analysisResult.centerAspect)}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">En yüksek tepe</span>
                    <span className="text-yellow-400 font-semibold">{analysisResult.highestPeaks[0]?.elevation} m</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Ortalama eğim</span>
                    <span className="text-gray-200 font-semibold">
                      {isFinite(analysisResult.avgSlope) ? `${analysisResult.avgSlope.toFixed(0)}°` : '—'}
                    </span>
                  </div>
                </div>
              </div>
            )}

            <MapComponent
              selectedPoint={selectedPoint}
              highestPeaks={analysisResult?.highestPeaks || []}
              scan={analysisResult?.scan}
              onMapClick={handleMapClick}
            />
            {statusCard}
          </div>
        )}

        {/* Split View Mode */}
        {viewMode === 'split' && analysisResult && (
          <div className="w-full h-full flex">
            {/* Left: 2D Map */}
            <div className="flex-1 relative border-r border-dark-200" suppressHydrationWarning>
              <div className="absolute top-4 left-14 z-[900] glass-card px-3 py-2 rounded-lg pointer-events-none">
                <p className="text-sm font-semibold text-gray-200">2D Arazi</p>
              </div>
              <MapComponent
                selectedPoint={selectedPoint}
                highestPeaks={analysisResult.highestPeaks}
                scan={analysisResult.scan}
                onMapClick={handleMapClick}
              />
              {statusCard}
            </div>

            {/* Right: 3D View */}
            <div className="flex-1 relative bg-dark-300">
              <div className="absolute top-4 left-4 z-[900] glass-card px-3 py-2 rounded-lg pointer-events-none">
                <p className="text-sm font-semibold text-gray-200">3D Arazi</p>
              </div>
              <div className="w-full h-full">
                <StationTerrain3D
                  selectedPoint={selectedPoint ? [selectedPoint.lat, selectedPoint.lon] : null}
                  scanBounds={analysisResult.scan.bounds}
                />
              </div>
            </div>
          </div>
        )}

        {/* 3D Fullscreen Mode */}
        {viewMode === '3d' && analysisResult && (
          <div className="w-full h-full relative bg-dark-300">
            <div className="absolute top-4 left-4 z-[900] glass-card p-4 rounded-xl pointer-events-none">
              <h3 className="font-semibold text-gray-200 mb-2">3D Arazi</h3>
              <div className="space-y-1 text-sm">
                <p className="text-gray-400">
                  En yüksek tepe: <span className="text-yellow-400 font-semibold">{analysisResult.highestPeaks[0]?.elevation} m</span>
                </p>
                <p className="text-gray-400">
                  Ortalama eğim: <span className="text-gray-200 font-semibold">{isFinite(analysisResult.avgSlope) ? `${analysisResult.avgSlope.toFixed(0)}°` : '—'}</span>
                </p>
              </div>
            </div>
            <div className="w-full h-full">
              <StationTerrain3D
                selectedPoint={selectedPoint ? [selectedPoint.lat, selectedPoint.lon] : null}
                scanBounds={analysisResult.scan.bounds}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
