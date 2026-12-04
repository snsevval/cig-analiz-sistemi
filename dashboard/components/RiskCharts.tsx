'use client'

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  LineChart,
  Line,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
  ComposedChart,
} from 'recharts'

interface RiskDataPoint {
  timestamp: string
  hs_cm: number
  temperature: number
  wind_speed: number
  wind_direction?: number
  risk_score: number
  risk_level: string
  hs_change_24h: number
  risk_structural: number
  risk_loading: number
  risk_trigger: number
  risk_terrain: number
  risk_aspect: number
}

interface LayerData {
  i: number
  z_bot_cm: number
  z_top_cm: number
  thickness_cm: number
  density_kg_m3?: number
  temperature_C?: number
  grain_size_mm?: number
  grain_type?: number | string
  hardness?: number
}

interface ProDataPoint {
  timestamp: string
  layers: LayerData[]
  slab_present?: boolean
  weak_layer_depth_cm?: number
  weak_layer_grain_type?: number | string
  slab_thickness_cm?: number
  slab_hardness_avg?: number
}

interface RiskChartsProps {
  riskData: RiskDataPoint[]
  slope: number
  aspectName: string
  proData?: ProDataPoint[]
}

interface RiskDataPointV3 extends RiskDataPoint {
  // V3 components
  S_snowpack_instability_v3?: number
  M_meteo_trigger_v3?: number
  loading_snow_v3?: number
  wind_slab_v3?: number
  warming_rain_v3?: number
  core_SM?: number
  risk_score_v3_0_100?: number
  risk_level_v3?: string
}

type RiskAggMode = 'daily_max' | 'daily_p95' | 'daily_avg' | 'hourly'

// ===============================
// NiViz-like grain colors
// ===============================
const GRAIN_COLORS: Record<string, string> = {
  PP: '#b7ff4a',
  DF: '#116b2d',
  RG: '#f2b6c1',
  FC: '#a9d7f5',
  DH: '#0b2cff',
  SH: '#ff00ff',
  MFCR: '#ff0000',
  IF: '#00d7df',
  OTHER: '#64748b',
}

// ✅ normalizeGrainType
const normalizeGrainType = (grainType: number | string | undefined): string => {
  if (grainType === undefined || grainType === null) return 'OTHER'

  if (typeof grainType === 'string') {
    const s = grainType.trim().toUpperCase()
    if (s.startsWith('PP')) return 'PP'
    if (s.startsWith('DF')) return 'DF'
    if (s.startsWith('RG')) return 'RG'
    if (s.includes('FC')) return 'FC'
    if (s.includes('DH')) return 'DH'
    if (s.includes('SH')) return 'SH'
    if ((s.includes('MF') && s.includes('CR')) || s.includes('MFCR')) return 'MFCR'
    if (s.startsWith('IF')) return 'IF'

    const n = Number.parseInt(s)
    if (Number.isFinite(n)) {
      const first = Math.floor(n / 100)
      if (first === 1) return 'PP'
      if (first === 2) return 'DF'
      if (first === 3) return 'RG'
      if (first === 4) return 'FC'
      if (first === 5) return 'DH'
      if (first === 6) return 'SH'
      if (first === 7) return 'MFCR'
      if (first === 8) return 'IF'
    }
    return 'OTHER'
  }

  const n = grainType
  const first = Math.floor(n / 100)
  if (first === 1) return 'PP'
  if (first === 2) return 'DF'
  if (first === 3) return 'RG'
  if (first === 4) return 'FC'
  if (first === 5) return 'DH'
  if (first === 6) return 'SH'
  if (first === 7) return 'MFCR'
  if (first === 8) return 'IF'
  return 'OTHER'
}

const getGrainColor = (grainType: number | string | undefined): string => {
  const k = normalizeGrainType(grainType)
  return GRAIN_COLORS[k] ?? GRAIN_COLORS.OTHER
}

// ✅ getHardnessOpacity
const getHardnessOpacity = (hardness: number | null | undefined): number => {
  if (hardness === null || hardness === undefined) return 0.45

  const h = Number(hardness)
  if (!Number.isFinite(h)) return 0.45

  if (h < 0) {
    const clamped = Math.max(-6, Math.min(-1, h))
    const t = (clamped - (-1)) / (-6 - (-1))
    const op = 0.35 + t * (1.0 - 0.35)
    return Math.max(0.25, Math.min(1.0, op))
  }

  const clamped = Math.max(0, Math.min(5, h))
  const t = clamped / 5
  const op = 0.35 + t * (1.0 - 0.35)
  return Math.max(0.25, Math.min(1.0, op))
}

const toWeakY = (weakDepthOrZ: number | null | undefined, layers: LayerData[]): number | null => {
  if (weakDepthOrZ === null || weakDepthOrZ === undefined) return null
  if (!layers || !layers.length) return null

  const maxZ = Math.max(...layers.map((l) => Number(l.z_top_cm ?? 0)))
  const v = Number(weakDepthOrZ)

  if (!Number.isFinite(v) || !Number.isFinite(maxZ) || maxZ <= 0) return null

  const looksLikeDepthFromSurface = v >= 0 && v <= Math.min(250, maxZ * 0.6)

  return looksLikeDepthFromSurface ? maxZ - v : v
}

// ✅ Layer Paketleme
type PackedLayer = {
  grain_key: string
  grain_type_repr: number | string | undefined
  z_bot_cm: number
  z_top_cm: number
  thickness_cm: number
  hardness_avg: number | null
  density_avg: number | null
}

const packAdjacentLayers = (layers: LayerData[]): PackedLayer[] => {
  const safe = (layers || [])
    .filter(l =>
      typeof l.z_bot_cm === 'number' &&
      typeof l.z_top_cm === 'number' &&
      Number.isFinite(l.z_bot_cm) &&
      Number.isFinite(l.z_top_cm)
    )
    .slice()
    .sort((a, b) => a.z_bot_cm - b.z_bot_cm)

  const packs: PackedLayer[] = []
  let cur: PackedLayer | null = null
  let hardSum = 0
  let hardN = 0
  let densSum = 0
  let densN = 0

  const flush = () => {
    if (!cur) return
    packs.push({
      ...cur,
      hardness_avg: hardN ? hardSum / hardN : null,
      density_avg: densN ? densSum / densN : null,
    })
  }

  for (const l of safe) {
    const grain_key = normalizeGrainType(l.grain_type)
    const thickness = typeof l.thickness_cm === 'number' ? l.thickness_cm : (l.z_top_cm - l.z_bot_cm)

    const h = typeof l.hardness === 'number' && Number.isFinite(l.hardness) ? l.hardness : null
    const d = typeof l.density_kg_m3 === 'number' && Number.isFinite(l.density_kg_m3) ? l.density_kg_m3 : null

    if (!cur) {
      cur = {
        grain_key,
        grain_type_repr: l.grain_type,
        z_bot_cm: l.z_bot_cm,
        z_top_cm: l.z_top_cm,
        thickness_cm: Math.max(0, thickness),
        hardness_avg: null,
        density_avg: null,
      }
      hardSum = h ?? 0
      hardN = h != null ? 1 : 0
      densSum = d ?? 0
      densN = d != null ? 1 : 0
      continue
    }

    if (cur.grain_key === grain_key) {
      cur.z_top_cm = l.z_top_cm
      cur.thickness_cm += Math.max(0, thickness)
      if (h != null) { hardSum += h; hardN += 1 }
      if (d != null) { densSum += d; densN += 1 }
    } else {
      flush()
      cur = {
        grain_key,
        grain_type_repr: l.grain_type,
        z_bot_cm: l.z_bot_cm,
        z_top_cm: l.z_top_cm,
        thickness_cm: Math.max(0, thickness),
        hardness_avg: null,
        density_avg: null,
      }
      hardSum = h ?? 0
      hardN = h != null ? 1 : 0
      densSum = d ?? 0
      densN = d != null ? 1 : 0
    }
  }

  flush()
  return packs
}

// ========================================
// 🎨 SVG Layer Profile Component
// ========================================
interface LayerProfileSVGProps {
  layerVizData: any[]
  layerScatterData: any[]
}

function LayerProfileSVG({ layerVizData, layerScatterData }: LayerProfileSVGProps) {
  const [hoveredLayer, setHoveredLayer] = useState<any>(null)
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 })

  const columnWidth = 12
  const chartWidth = Math.max(1200, layerVizData.length * columnWidth)
  const chartHeight = 700
  const margin = { top: 10, right: 20, bottom: 80, left: 50 }
  const innerWidth = chartWidth - margin.left - margin.right
  const innerHeight = chartHeight - margin.top - margin.bottom

  const maxZ = useMemo(() => {
    let max = 0
    layerScatterData.forEach(item => {
      if (item.z_top_cm > max) max = item.z_top_cm
    })
    return max || 300
  }, [layerScatterData])

  const scaleY = useCallback((z_cm: number) => {
    return innerHeight - (z_cm / maxZ) * innerHeight
  }, [maxZ, innerHeight])

  const groupedByTs = useMemo(() => {
    const groups: { [key: number]: any[] } = {}
    layerScatterData.forEach(item => {
      const idx = item.tsIndex
      if (!groups[idx]) groups[idx] = []
      groups[idx].push(item)
    })
    return groups
  }, [layerScatterData])

  return (
    <div className="overflow-x-auto w-full">
      <div style={{ width: chartWidth, minHeight: chartHeight }}>
        <svg width={chartWidth} height={chartHeight}>
          <defs>
            <pattern id="weakPattern" patternUnits="userSpaceOnUse" width="4" height="4">
              <path d="M-1,1 l2,-2 M0,4 l4,-4 M3,5 l2,-2" stroke="#fbbf24" strokeWidth="0.5" />
            </pattern>
          </defs>

          <g transform={`translate(${margin.left},${margin.top})`}>
            {/* Grid lines */}
            {Array.from({ length: Math.ceil(maxZ / 25) + 1 }, (_, i) => i * 25).map(z => (
              <line
                key={z}
                x1={0}
                y1={scaleY(z)}
                x2={innerWidth}
                y2={scaleY(z)}
                stroke="#374151"
                strokeDasharray="3 3"
                strokeWidth={0.5}
              />
            ))}

            {/* Y-axis labels */}
            {Array.from({ length: Math.ceil(maxZ / 50) + 1 }, (_, i) => i * 50).map(z => (
              <text
                key={z}
                x={-8}
                y={scaleY(z)}
                fill="#9CA3AF"
                fontSize="12"
                fontWeight="500"
                textAnchor="end"
                dominantBaseline="middle"
              >
                {z}
              </text>
            ))}

            {/* Y-axis line */}
            <line x1={0} y1={0} x2={0} y2={innerHeight} stroke="#9CA3AF" strokeWidth={1} />

            {/* Y-axis label */}
            <text
              x={-35}
              y={innerHeight / 2}
              fill="#9CA3AF"
              fontSize="13"
              fontWeight="600"
              textAnchor="middle"
              transform={`rotate(-90, -35, ${innerHeight / 2})`}
            >
              Height (cm)
            </text>

            {/* Layer columns */}
            {Object.entries(groupedByTs).map(([tsIdxStr, items]) => {
              const tsIdx = parseInt(tsIdxStr)
              const x = tsIdx * columnWidth
              const ts = layerVizData[tsIdx]
              if (!ts) return null

              return (
                <g key={tsIdx}>
                  {items
                    .filter(item => item.kind === 'layer')
                    .map((layer, i) => {
                      const yTop = scaleY(layer.z_top_cm)
                      const yBot = scaleY(layer.z_bot_cm)
                      const height = Math.max(1, yBot - yTop)

                      return (
                        <rect
                          key={`${tsIdx}-${i}`}
                          x={x}
                          y={yTop}
                          width={columnWidth - 1}
                          height={height}
                          fill={layer.color}
                          fillOpacity={layer.opacity}
                          stroke={layer.isWeak ? '#fbbf24' : layer.slab_present ? '#ef4444' : 'none'}
                          strokeWidth={layer.isWeak ? 1.5 : layer.slab_present ? 1 : 0}
                          onMouseEnter={(e) => {
                            setHoveredLayer(layer)
                            setMousePos({ x: e.clientX, y: e.clientY })
                          }}
                          onMouseLeave={() => setHoveredLayer(null)}
                          style={{ cursor: 'pointer' }}
                        />
                      )
                    })}

                  {/* Weak layer marker */}
                  {items
                    .filter(item => item.kind === 'weak')
                    .map((weak, i) => {
                      const y = scaleY(weak.z_top_cm)
                      return (
                        <circle
                          key={`weak-${tsIdx}-${i}`}
                          cx={x + columnWidth / 2}
                          cy={y}
                          r={3}
                          fill="#f59e0b"
                          stroke="#000"
                          strokeWidth={0.5}
                          onMouseEnter={(e) => {
                            setHoveredLayer(weak)
                            setMousePos({ x: e.clientX, y: e.clientY })
                          }}
                          onMouseLeave={() => setHoveredLayer(null)}
                        />
                      )
                    })}
                </g>
              )
            })}

            {/* X-axis */}
            <line
              x1={0}
              y1={innerHeight}
              x2={innerWidth}
              y2={innerHeight}
              stroke="#9CA3AF"
              strokeWidth={1}
            />

            {/* X-axis labels */}
            {layerVizData.map((ts, idx) => {
              if (idx % Math.max(1, Math.floor(layerVizData.length / 20)) !== 0) return null
              const x = idx * columnWidth

              return (
                <text
                  key={idx}
                  x={x + columnWidth / 2}
                  y={innerHeight + 15}
                  fill="#9CA3AF"
                  fontSize="8"
                  textAnchor="end"
                  transform={`rotate(-45, ${x + columnWidth / 2}, ${innerHeight + 15})`}
                >
                  {ts.dateStr} {ts.timeStr}
                </text>
              )
            })}
          </g>
        </svg>

        {/* Tooltip */}
        {hoveredLayer && (
          <div
            className="fixed bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-lg p-3 shadow-lg max-w-xs pointer-events-none z-50"
            style={{
              left: mousePos.x + 10,
              top: mousePos.y + 10,
            }}
          >
            <p className="text-xs font-semibold text-gray-200 mb-2">
              {hoveredLayer.dateStr} {hoveredLayer.timeStr}
            </p>
            <div className="space-y-1 text-[10px]">
              {hoveredLayer.kind === 'weak' ? (
                <>
                  <p className="text-orange-300">
                    <span className="font-medium">Weak layer marker</span>
                  </p>
                  <p className="text-gray-300">
                    <span className="font-medium">Y:</span> {Number(hoveredLayer.z_top_cm ?? 0).toFixed(1)} cm
                  </p>
                  <p className="text-gray-300">
                    <span className="font-medium">Grain:</span> {String(hoveredLayer.grain_type ?? '-')}
                  </p>
                </>
              ) : (
                <>
                  <p className="text-gray-300">
                    <span className="font-medium">Layer {hoveredLayer.layerIndex}:</span>{' '}
                    {Number(hoveredLayer.z_bot_cm ?? 0).toFixed(1)} - {Number(hoveredLayer.z_top_cm ?? 0).toFixed(1)} cm
                  </p>
                  <p className="text-gray-300">
                    <span className="font-medium">Thickness:</span> {Number(hoveredLayer.thickness_cm ?? 0).toFixed(1)} cm
                  </p>
                  <p className="text-gray-300">
                    <span className="font-medium">Grain:</span> {String(hoveredLayer.grain_type ?? '-')}
                    {hoveredLayer.isWeak && <span className="text-orange-300 ml-1">⚠️ WEAK</span>}
                  </p>
                  <p className="text-gray-300">
                    <span className="font-medium">Hardness:</span>{' '}
                    {hoveredLayer.hardness != null ? Number(hoveredLayer.hardness).toFixed(1) : 'N/A'}
                  </p>
                  {hoveredLayer.density_kg_m3 && (
                    <p className="text-gray-300">
                      <span className="font-medium">Density:</span> {Number(hoveredLayer.density_kg_m3).toFixed(0)} kg/m³
                    </p>
                  )}
                </>
              )}
            </div>

            {hoveredLayer.slab_present && hoveredLayer.kind !== 'weak' && (
              <div className="mt-2 pt-2 border-t border-white/10">
                <p className="text-orange-400 text-[10px] font-semibold">🔴 SLAB STRUCTURE DETECTED</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

// ========================================
// 🎯 Main RiskCharts Component
// ========================================
export default function RiskCharts({ riskData, slope, aspectName, proData }: RiskChartsProps) {
  
  useEffect(() => {
    console.log('🧱 [RiskCharts] proData:', proData)
    console.log('🧱 [RiskCharts] proData len:', proData?.length)
    console.log('🧱 [RiskCharts] proData[0]:', proData?.[0])
    console.log('🧱 [RiskCharts] proData[0]?.layers:', proData?.[0]?.layers)
  }, [proData])

  const [startIndex, setStartIndex] = useState(0)
  const [endIndex, setEndIndex] = useState<number | null>(null)
  const [riskMode, setRiskMode] = useState<RiskAggMode>('daily_max')

  const startInputRef = useRef<HTMLInputElement | null>(null)
  const endInputRef = useRef<HTMLInputElement | null>(null)

  // 🆕 ÖNCE proMap oluştur (hourlyData'dan önce olmalı)
  const proMap = useMemo(() => {
    const m = new Map<string, ProDataPoint>()
    ;(proData || []).forEach((p) => {
      if (!p?.timestamp) return
      const key = new Date(p.timestamp).toISOString().slice(0, 13) // YYYY-MM-DDTHH
      m.set(key, p)
    })
    return m
  }, [proData])

  // ✅ TİP DÜZELTME: RiskDataPointV3 olarak cast et + proData merge
  const hourlyData = useMemo(() => {
    return (riskData || []).map((item) => {
      const d = new Date(item.timestamp)
      const dateKey = d.toISOString().slice(0, 10)
      const dateStr = d.toLocaleDateString('tr-TR', { day: '2-digit', month: '2-digit' })
      const timeStr = d.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })

      // 🆕 proData ile eşleştir (timestamp bazında)
      const hourKey = d.toISOString().slice(0, 13)
      const pro = proMap.get(hourKey)

      return {
        ...item,
        datetime: d,
        dateKey,
        dateStr,
        timeStr,
        dateTimeLabel: `${dateStr} ${timeStr}`,
        
        // 🆕 PRO DATA EKLE (weak/slab bilgileri)
        has_weak: pro?.slab_present !== undefined ? true : false,  // proxy olarak
        has_slab: pro?.slab_present || false,
        weak_layer_depth_cm: pro?.weak_layer_depth_cm ?? null,
        weak_layer_grain_type: pro?.weak_layer_grain_type ?? null,
        slab_thickness_cm: pro?.slab_thickness_cm ?? null,
        slab_hardness_avg: pro?.slab_hardness_avg ?? null,
        slab_flag: pro?.slab_present ? 1 : 0,
      } as RiskDataPointV3 & {
        datetime: Date
        dateKey: string
        dateStr: string
        timeStr: string
        dateTimeLabel: string
        has_weak: boolean
        has_slab: boolean
        weak_layer_depth_cm: number | null
        weak_layer_grain_type: number | string | null
        slab_thickness_cm: number | null
        slab_hardness_avg: number | null
        slab_flag: number
      }
    })
  }, [riskData, proMap])

// hourlyData + proData birleşmiş veri
const hourlyDataWithPro = useMemo(() => {
  return hourlyData.map((h) => {
    const key = h.datetime.toISOString().slice(0, 13)
    const p = proMap.get(key)

    return {
      ...h,
      slab_flag: p?.slab_present ? 1 : 0,
      slab_thickness_cm: p?.slab_thickness_cm ?? null,
      slab_hardness_avg: p?.slab_hardness_avg ?? null,
    }
  })
}, [hourlyData, proMap])


  const dailyData = useMemo(() => {
    const grouped = new Map<string, typeof hourlyData>()

    hourlyData.forEach((item) => {
      const key = item.dateKey
      if (!grouped.has(key)) grouped.set(key, [])
      grouped.get(key)!.push(item)
    })

    const avg = (arr: number[]) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0)
    const max = (arr: number[]) => (arr.length ? Math.max(...arr) : 0)
    const pctl = (arr: number[], p: number) => {
      if (!arr.length) return 0
      const a = [...arr].sort((x, y) => x - y)
      const idx = Math.min(a.length - 1, Math.max(0, Math.round((p / 100) * (a.length - 1))))
      return a[idx]
    }

    const result = Array.from(grouped.entries())
      .map(([dateKey, items]) => {
        const windDirs = items
          .map((i) => i.wind_direction)
          .filter((v): v is number => v !== undefined && v !== null)

        const labelStr = items[0].datetime.toLocaleDateString('tr-TR', {
          day: '2-digit',
          month: '2-digit',
        })

        const riskArrV3 = items.map((i) => i.risk_score_v3_0_100 || 0)

        return {
          dateKey,
          dateStr: labelStr,
          datetime: items[0].datetime,

          // 🆕 V3 risk skorları (0-100)
          risk_avg_v3: avg(riskArrV3),
          risk_max_v3: max(riskArrV3),
          risk_p95_v3: pctl(riskArrV3, 95),

          // Eski skorlar da kalsın (backward compat)
          risk_avg: avg(items.map((i) => i.risk_score)),
          risk_max: max(items.map((i) => i.risk_score)),
          risk_p95: pctl(items.map((i) => i.risk_score), 95),

          hs_cm: avg(items.map((i) => i.hs_cm)),
          temperature: avg(items.map((i) => i.temperature)),
          wind_speed: avg(items.map((i) => i.wind_speed)),
          wind_direction: windDirs.length ? avg(windDirs) : undefined,
          hs_change_24h: avg(items.map((i) => i.hs_change_24h)),
          risk_structural: avg(items.map((i) => i.risk_structural)),
          risk_loading: avg(items.map((i) => i.risk_loading)),
          risk_trigger: avg(items.map((i) => i.risk_trigger)),
          risk_terrain: avg(items.map((i) => i.risk_terrain)),
          risk_aspect: avg(items.map((i) => i.risk_aspect)),
        }
      })
      .sort((a, b) => a.datetime.getTime() - b.datetime.getTime())

    return result
  }, [hourlyData])

  const layerVizData = useMemo(() => {
    if (!proData || !Array.isArray(proData)) return []

    return proData
      .filter(p =>
        p &&
        Array.isArray(p.layers) &&
        p.layers.length > 0 &&
        p.layers.some(l =>
          typeof l.z_top_cm === 'number' &&
          typeof l.z_bot_cm === 'number' &&
          typeof l.thickness_cm === 'number'
        )
      )
      .map((p) => {
        const d = new Date(p.timestamp)
        if (isNaN(d.getTime())) return null

        return {
          timestamp: p.timestamp,
          dateStr: d.toLocaleDateString('tr-TR', { day: '2-digit', month: '2-digit' }),
          timeStr: d.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }),
          datetime: d,
          layers: p.layers.filter(l =>
            typeof l.z_top_cm === 'number' &&
            typeof l.z_bot_cm === 'number' &&
            typeof l.thickness_cm === 'number'
          ),
          slab_present: !!p.slab_present,
          weak_layer_depth_cm:
            typeof p.weak_layer_depth_cm === 'number'
              ? p.weak_layer_depth_cm
              : null,
          weak_layer_grain_type: p.weak_layer_grain_type,
          slab_thickness_cm: 
            typeof p.slab_thickness_cm === 'number'
              ? p.slab_thickness_cm
              : null,
          slab_hardness_avg:
            typeof p.slab_hardness_avg === 'number'
              ? p.slab_hardness_avg
              : null,
        }
      })
      .filter((item): item is NonNullable<typeof item> => item !== null)
      .sort((a, b) => a.datetime.getTime() - b.datetime.getTime())
  }, [proData])

  const maxIdx = Math.max(0, dailyData.length - 1)
  const safeEndIndex = endIndex ?? maxIdx

  const dateKeyToIndex = useMemo(() => {
    const m = new Map<string, number>()
    dailyData.forEach((d, i) => m.set(d.dateKey, i))
    return m
  }, [dailyData])

  useEffect(() => {
    if (!dailyData.length) {
      setStartIndex(0)
      setEndIndex(null)
      return
    }

    setStartIndex((s) => Math.min(Math.max(0, s), dailyData.length - 1))

    setEndIndex((e) => {
      const next = e ?? dailyData.length - 1
      return Math.min(Math.max(0, next), dailyData.length - 1)
    })
  }, [dailyData.length])

  const filteredDailyForRange = useMemo(() => {
    if (!dailyData.length) return dailyData
    const s = Math.min(startIndex, safeEndIndex)
    const e = Math.max(startIndex, safeEndIndex)
    return dailyData.slice(s, e + 1)
  }, [dailyData, startIndex, safeEndIndex])

  const filteredHourlyForRange = useMemo(() => {
    if (!hourlyData.length || !dailyData.length) return hourlyData

    const s = Math.min(startIndex, safeEndIndex)
    const e = Math.max(startIndex, safeEndIndex)

    const startDay = dailyData[s]?.datetime
    const endDay = dailyData[e]?.datetime
    if (!startDay || !endDay) return hourlyData

    const startMs = new Date(startDay.toISOString().slice(0, 10) + 'T00:00:00').getTime()
    const endMs = new Date(endDay.toISOString().slice(0, 10) + 'T23:59:59').getTime()

    return hourlyData.filter((x) => {
      const t = x.datetime.getTime()
      return t >= startMs && t <= endMs
    })
  }, [hourlyData, dailyData, startIndex, safeEndIndex])

  const riskKey = useMemo(() => {
   
    return 'risk_max_v3'
  }, [riskMode])

  const layerScatterData = useMemo(() => {
    if (!layerVizData.length) return []

    return layerVizData.flatMap((ts, tsIdx) => {
      const packed = packAdjacentLayers(ts.layers)

      const layerRects = packed
        .filter(p => p.thickness_cm > 0)
        .map((p, packIdx) => {
          const isWeak = p.grain_key === 'FC' || p.grain_key === 'DH' || p.grain_key === 'SH'
          const color = GRAIN_COLORS[p.grain_key] ?? GRAIN_COLORS.OTHER
          const opacity = getHardnessOpacity(p.hardness_avg ?? undefined)

          return {
            kind: 'layer' as const,
            tsIndex: tsIdx,
            dateStr: ts.dateStr,
            timeStr: ts.timeStr,
            timestamp: ts.timestamp,
            layerIndex: packIdx,
            z_bot_cm: p.z_bot_cm,
            z_top_cm: p.z_top_cm,
            thickness_cm: p.thickness_cm,
            grain_type: p.grain_type_repr,
            grain_key: p.grain_key,
            hardness: p.hardness_avg,
            density_kg_m3: p.density_avg,
            color,
            opacity,
            isWeak,
            slab_present: ts.slab_present,
          }
        })

      const weakY = toWeakY(ts.weak_layer_depth_cm ?? null, ts.layers)
      const weakMarker =
        typeof weakY === 'number' && !isNaN(weakY)
          ? [
              {
                kind: 'weak' as const,
                tsIndex: tsIdx,
                dateStr: ts.dateStr,
                timeStr: ts.timeStr,
                timestamp: ts.timestamp,
                layerIndex: -1,
                z_bot_cm: weakY,
                z_top_cm: weakY,
                thickness_cm: 0,
                grain_type: ts.weak_layer_grain_type,
                grain_key: normalizeGrainType(ts.weak_layer_grain_type),
                hardness: null,
                density_kg_m3: null,
                color: '#f59e0b',
                opacity: 1,
                isWeak: true,
                slab_present: ts.slab_present,
              },
            ]
          : []

      return [...layerRects, ...weakMarker]
    })
  }, [layerVizData])

   const CompactDetailedTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload
      const isHourly = 'timeStr' in data

      // Risk rengi
      const riskScore = data.risk_score_v3_0_100 || 0
      let riskColor = '#10B981' // green
      let riskIcon = '🟢'
      let riskLabel = 'Low'
      
      if (riskScore >= 80) {
        riskColor = '#EF4444'
        riskIcon = '🔴'
        riskLabel = 'Very High'
      } else if (riskScore >= 60) {
        riskColor = '#F97316'
        riskIcon = '🟠'
        riskLabel = 'High'
      } else if (riskScore >= 40) {
        riskColor = '#FBBF24'
        riskIcon = '🟡'
        riskLabel = 'Moderate'
      } else if (riskScore >= 20) {
        riskColor = '#10B981'
        riskIcon = '🟢'
        riskLabel = 'Low'
      }

      return (
        <div className="bg-[#0f172a]/98 backdrop-blur-xl border border-white/20 rounded-lg p-3 shadow-2xl max-w-xs">
          {/* Header - Tarih + Skor */}
          <div className="border-b border-white/10 pb-2 mb-2">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-bold text-white">
                {data.dateStr} {isHourly ? `• ${data.timeStr}` : ''}
              </p>
              <p className="text-sm font-bold flex items-center gap-1" style={{ color: riskColor }}>
                {riskIcon}
                <span className="tabular-nums">
                  {typeof riskScore === 'number' ? riskScore.toFixed(1) : '-'}
                </span>
              </p>
            </div>
            <p className="text-[9px] text-gray-400 mt-0.5">{riskLabel}</p>
          </div>

          {/* 🔵 S - SNOWPACK */}
          <div className="space-y-1.5 mb-2">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-semibold text-blue-300">🔵 S Structure</p>
              <p className="text-xs font-bold text-blue-200">
                {typeof data.S_snowpack_instability_v3 === 'number' 
                  ? data.S_snowpack_instability_v3.toFixed(3) 
                  : '-'}
              </p>
            </div>
            <div className="pl-3 space-y-0.5 text-[9px] text-gray-300">
              <div className="flex justify-between">
                <span>Weak:</span>
                <span className="font-mono">{data.weak_layer_depth_cm ? `✓ ${data.weak_layer_depth_cm.toFixed(0)}cm` : '✗'}</span>
              </div>
              <div className="flex justify-between">
                <span>Slab:</span>
                <span className="font-mono">{data.slab_thickness_cm ? `✓ ${data.slab_thickness_cm.toFixed(0)}cm` : '✗'}</span>
              </div>
              {data.slab_hardness_avg && (
                <div className="flex justify-between">
                  <span>Hardness:</span>
                  <span className="font-mono">{data.slab_hardness_avg.toFixed(1)}</span>
                </div>
              )}
            </div>
          </div>

          {/* 🟣 M - METEOROLOGY */}
          <div className="space-y-1.5 mb-2">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-semibold text-purple-300">🟣 M Trigger</p>
              <p className="text-xs font-bold text-purple-200">
                {typeof data.M_meteo_trigger_v3 === 'number' 
                  ? data.M_meteo_trigger_v3.toFixed(3) 
                  : '-'}
              </p>
            </div>
            <div className="pl-3 space-y-0.5 text-[9px] text-gray-300">
              {typeof data.loading_snow_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>Loading:</span>
                  <span className="font-mono text-blue-300">{data.loading_snow_v3.toFixed(3)}</span>
                </div>
              )}
              {typeof data.wind_slab_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>Wind:</span>
                  <span className="font-mono text-green-300">{data.wind_slab_v3.toFixed(3)}</span>
                </div>
              )}
              {typeof data.warming_rain_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>Warming:</span>
                  <span className="font-mono text-orange-300">{data.warming_rain_v3.toFixed(3)}</span>
                </div>
              )}
            </div>
          </div>

          {/* METEO DATA */}
          <div className="border-t border-white/10 pt-1.5 space-y-0.5 text-[9px] text-gray-400">
            {typeof data.hs_cm === 'number' && (
              <div className="flex justify-between">
                <span>Snow:</span>
                <span className="font-mono text-gray-300">{data.hs_cm.toFixed(0)} cm</span>
              </div>
            )}
            {typeof data.temperature === 'number' && (
              <div className="flex justify-between">
                <span>Temp:</span>
                <span className="font-mono text-gray-300">{data.temperature.toFixed(1)}°C</span>
              </div>
            )}
            {typeof data.wind_speed === 'number' && (
              <div className="flex justify-between">
                <span>Wind:</span>
                <span className="font-mono text-gray-300">{data.wind_speed.toFixed(1)} m/s</span>
              </div>
            )}
          </div>
        </div>
      )
    }
    return null
  }

    const SimpleTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload
      const isHourly = 'timeStr' in data

      return (
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-lg p-3 shadow-lg">
          <p className="text-xs font-semibold text-gray-200 mb-2">
            {data.dateStr} {isHourly ? `- ${data.timeStr}` : ''}
          </p>
          <div className="space-y-1 text-[11px]">
            {payload.map((entry: any, index: number) => {
              const v = entry.value
              const txt = typeof v === 'number' ? v.toFixed(2) : String(v ?? '-')
              return (
                <p key={index} style={{ color: entry.color }}>
                  <span className="font-medium">{entry.name}:</span> {txt}
                </p>
              )
            })}
          </div>
        </div>
      )
    }
    return null
  }

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload
      const isHourly = 'timeStr' in data

      return (
        <div className="bg-[#0f172a]/98 backdrop-blur-xl border border-white/20 rounded-lg p-4 shadow-2xl max-w-sm">
          {/* Header */}
          <div className="border-b border-white/10 pb-2 mb-3">
            <p className="text-sm font-bold text-white">
              {data.dateStr} {isHourly ? `• ${data.timeStr}` : ''}
            </p>
          </div>

          {/* 🔴 FINAL RISK SCORE */}
          <div className="bg-gradient-to-r from-orange-500/20 to-red-500/20 rounded-lg p-2 mb-3 border border-orange-500/30">
            <p className="text-xs text-orange-200 font-semibold mb-1"> FINAL RISK SCORE</p>
            <p className="text-2xl font-bold text-white">
              {typeof data.risk_score_v3_0_100 === 'number' 
                ? data.risk_score_v3_0_100.toFixed(1) 
                : '-'}
              <span className="text-sm text-gray-400 ml-1">/ 100</span>
            </p>
            <p className="text-[10px] text-gray-400 mt-1">
              {data.risk_score_v3_0_100 >= 80 ? '🔴 Very High' :
               data.risk_score_v3_0_100 >= 60 ? '🟠 High' :
               data.risk_score_v3_0_100 >= 40 ? '🟡 Moderate' :
               data.risk_score_v3_0_100 >= 20 ? '🟢 Low' : '🟢 Very Low'}
            </p>
          </div>

          {/* 🔵 S - SNOWPACK STRUCTURE */}
          <div className="space-y-2 mb-3">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold text-blue-300"> Snowpack</p>
              <p className="text-sm font-bold text-blue-200">
                {typeof data.S_snowpack_instability_v3 === 'number' 
                  ? data.S_snowpack_instability_v3.toFixed(3) 
                  : '-'}
              </p>
            </div>
            
            {/* S detayları */}
            <div className="pl-4 space-y-1 text-[10px] text-gray-300">
              <div className="flex justify-between">
                <span>• Weak layer present:</span>
                <span className="font-mono">{data.has_weak ? '+' : '-'}</span>
              </div>
              {data.weak_layer_depth_cm !== undefined && data.weak_layer_depth_cm !== null && (
                <div className="flex justify-between">
                  <span>• Weak depth:</span>
                  <span className="font-mono">{data.weak_layer_depth_cm.toFixed(1)} cm</span>
                </div>
              )}
              <div className="flex justify-between">
                <span>• Slab present:</span>
                <span className="font-mono">{data.has_slab ? '+' : '-'}</span>
              </div>
              {data.slab_thickness_cm !== undefined && data.slab_thickness_cm !== null && data.slab_thickness_cm > 0 && (
                <div className="flex justify-between">
                  <span>• Slab thickness:</span>
                  <span className="font-mono">{data.slab_thickness_cm.toFixed(1)} cm</span>
                </div>
              )}
              {data.slab_hardness_avg !== undefined && data.slab_hardness_avg !== null && (
                <div className="flex justify-between">
                  <span>• Slab hardness:</span>
                  <span className="font-mono">{data.slab_hardness_avg.toFixed(1)}</span>
                </div>
              )}
            </div>
          </div>

          {/* 🟣 M - METEOROLOGY TRIGGER */}
          <div className="space-y-2 mb-3">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold text-purple-300"> Meteorology</p>
              <p className="text-sm font-bold text-purple-200">
                {typeof data.M_meteo_trigger_v3 === 'number' 
                  ? data.M_meteo_trigger_v3.toFixed(3) 
                  : '-'}
              </p>
            </div>
            
            {/* M detayları */}
            <div className="pl-4 space-y-1 text-[10px] text-gray-300">
              {typeof data.loading_snow_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>• Loading (snow):</span>
                  <span className="font-mono text-blue-300">{data.loading_snow_v3.toFixed(3)}</span>
                </div>
              )}
              {typeof data.wind_slab_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>• Wind slab:</span>
                  <span className="font-mono text-green-300">{data.wind_slab_v3.toFixed(3)}</span>
                </div>
              )}
              {typeof data.warming_rain_v3 === 'number' && (
                <div className="flex justify-between">
                  <span>• Warming/rain:</span>
                  <span className="font-mono text-orange-300">{data.warming_rain_v3.toFixed(3)}</span>
                </div>
              )}
              {typeof data.hs_change_24h === 'number' && (
                <div className="flex justify-between">
                  <span>• 24h snow change:</span>
                  <span className="font-mono">{data.hs_change_24h.toFixed(1)} cm</span>
                </div>
              )}
            </div>
          </div>

          {/*  METEO DATA */}
          <div className="border-t border-white/10 pt-2 space-y-1 text-[10px] text-gray-400">
            <p className="font-semibold text-gray-300 mb-1"> Meteorology Data</p>
            {typeof data.hs_cm === 'number' && (
              <div className="flex justify-between">
                <span>Snow depth:</span>
                <span className="font-mono text-gray-300">{data.hs_cm.toFixed(1)} cm</span>
              </div>
            )}
            {typeof data.temperature === 'number' && (
              <div className="flex justify-between">
                <span>Temperature:</span>
                <span className="font-mono text-gray-300">{data.temperature.toFixed(1)} °C</span>
              </div>
            )}
            {typeof data.wind_speed === 'number' && (
              <div className="flex justify-between">
                <span>Wind speed:</span>
                <span className="font-mono text-gray-300">{data.wind_speed.toFixed(1)} m/s</span>
              </div>
            )}
          </div>
        </div>
      )
    }
    return null
  }

  const getXAxisInterval = (dataLength: number) => {
    if (dataLength > 200) return Math.floor(dataLength / 20)
    if (dataLength > 100) return Math.floor(dataLength / 15)
    if (dataLength > 50) return Math.floor(dataLength / 10)
    return 'preserveStartEnd'
  }

  const setRangeDays = (days: number) => {
    if (!dailyData.length) return
    const e = dailyData.length - 1
    const s = Math.max(0, dailyData.length - days)
    setStartIndex(s)
    setEndIndex(e)
  }

  const openPicker = (ref: React.RefObject<HTMLInputElement>) => {
    const el = ref.current
    if (!el) return
    // @ts-ignore
    if (typeof el.showPicker === 'function') el.showPicker()
    else el.focus()
  }

  const minDateKey = dailyData[0]?.dateKey ?? ''
  const maxDateKey = dailyData[maxIdx]?.dateKey ?? ''

  const currentStartKey = dailyData[startIndex]?.dateKey ?? ''
  const currentEndKey = dailyData[safeEndIndex]?.dateKey ?? ''

  const startLabel = dailyData[startIndex]?.dateStr ?? '—'
  const endLabel = dailyData[safeEndIndex]?.dateStr ?? '—'

  const pxPerPoint = 6
  const hourlyWidth = Math.max(1100, filteredHourlyForRange.length * pxPerPoint)

  return (
    <div className="w-full space-y-4 pb-8 ">
      {/* Header */}
      <div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none px-4 py-3" style={{ background: 'rgba(10,10,10,0.92)' }}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-white">Risk Analysis Results</h2>
            <p className="text-gray-400 text-[11px] mt-1">
              Slope: {slope.toFixed(1)}° • Aspect: {aspectName} • {riskData.length} hours • {dailyData.length} days
            </p>
          </div>

          <div className="hidden md:flex items-center gap-2">
            <span className="text-[11px] text-gray-400">Range:</span>
            <span className="text-[11px] text-gray-200 bg-white/5 border border-white/10 px-2 py-1 rounded-full tabular-nums">
              {filteredDailyForRange.length > 0
                ? `${filteredDailyForRange[0]?.dateStr} → ${filteredDailyForRange[filteredDailyForRange.length - 1]?.dateStr}`
                : '—'}
            </span>
          </div>
        </div>
      </div>

      {/* ============================================================ */}
      {/*  V3 COMPONENT GRAPHS */}
      {/* ============================================================ */}
      
      {/* V3.1: S + M + R Ana Bileşenler - İYİLEŞTİRİLMİŞ */}
      <div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none p-4" style={{ background: 'rgba(10,10,10,0.95)' }} id="chart-component-breakdown">
        <div className="flex items-center justify-between gap-3 mb-3">
          <h3 className="text-sm font-semibold text-white">
              Component Breakdown
            <span className="text-gray-400 text-xs ml-2">• S (Snowpack) + M (Meteorology) → R (Risk)</span>
          </h3>
          <div className="flex items-center gap-2 text-[10px]">
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded bg-blue-500/30 border border-blue-500" />
              <span className="text-gray-300">S (Snowpack)</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded bg-purple-500/30 border border-purple-500" />
              <span className="text-gray-300">M (Meteo)</span>
            </div>
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 rounded bg-orange-500/30 border border-orange-500" />
              <span className="text-gray-300">R (Final Risk)</span>
            </div>
          </div>
        </div>

        <ResponsiveContainer width="100%" height={550}>
          <ComposedChart data={hourlyData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" strokeWidth={0.8} />
            
            <XAxis 
              dataKey="dateStr" 
              stroke="#9CA3AF" 
              angle={0} 
              height={55} 
              interval={getXAxisInterval(hourlyData.length)} 
              tick={{ fontSize: 11, fontWeight: 500 }} 
              tickMargin={8}
            />
            
            <YAxis 
              yAxisId="left"
              stroke="#9CA3AF" 
              domain={[0, 1]}
              ticks={[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]}
              style={{ fontSize: '13px', fontWeight: 500 }} 
              width={55}
              tickMargin={5}
              label={{ 
                value: 'S, M [0-1]', 
                angle: -90, 
                position: 'insideLeft', 
                style: { fontSize: 13, fill: '#9CA3AF', fontWeight: 700 } 
              }}
            />
            
            <YAxis 
              yAxisId="right"
              orientation="right"
              stroke="#FB923C" 
              domain={[0, 100]}
              ticks={[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]}
              style={{ fontSize: '13px', fontWeight: 500 }} 
              width={55}
              tickMargin={5}
              label={{ 
                value: 'Risk [0-100]', 
                angle: 90, 
                position: 'insideRight', 
                style: { fontSize: 13, fill: '#FB923C', fontWeight: 700 } 
              }}
            />
            
            <Tooltip content={<CustomTooltip />} />
            <Legend 
              wrapperStyle={{ fontSize: 13, opacity: 0.95, paddingTop: 15 }} 
              iconSize={16}
            />

            <ReferenceLine yAxisId="right" y={20} stroke="#10B981" strokeDasharray="3 3" strokeWidth={1.5} strokeOpacity={0.6} />
            <ReferenceLine yAxisId="right" y={40} stroke="#FBBF24" strokeDasharray="3 3" strokeWidth={1.5} strokeOpacity={0.6} />
            <ReferenceLine yAxisId="right" y={60} stroke="#F97316" strokeDasharray="3 3" strokeWidth={1.5} strokeOpacity={0.6} />
            <ReferenceLine yAxisId="right" y={80} stroke="#EF4444" strokeDasharray="3 3" strokeWidth={1.5} strokeOpacity={0.6} />

            <Area
              yAxisId="left"
              type="monotone"
              dataKey="S_snowpack_instability_v3"
              stroke="#3B82F6"
              fill="#3B82F6"
              fillOpacity={0.25}
              strokeWidth={3}
              name="S (Snowpack)"
            />

            <Area
              yAxisId="left"
              type="monotone"
              dataKey="M_meteo_trigger_v3"
              stroke="#8B5CF6"
              fill="#8B5CF6"
              fillOpacity={0.25}
              strokeWidth={3}
              name="M (Meteo)"
            />

            <Line
              yAxisId="right"
              type="monotone"
              dataKey="risk_score_v3_0_100"
              stroke="#FB923C"
              strokeWidth={4}
              dot={false}
              name="R (Final Risk)"
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* V3.1.5: Structure Score (S) + Slab Flag */}
<div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none p-4" style={{ background: 'rgba(10,10,10,0.95)' }}>
  <div className="flex items-center justify-between gap-3 mb-3">
    <h3 className="text-sm font-semibold text-white">
       (S) Structure Score + Slab Flag
      <span className="text-gray-400 text-xs ml-2">• weak+slab score (0-1) + slab 1/0</span>
    </h3>
  </div>

  <ResponsiveContainer width="100%" height={260}>
    <ComposedChart data={hourlyDataWithPro}>
      <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
      <XAxis
        dataKey="dateStr"
        stroke="#9CA3AF"
        height={45}
        interval={getXAxisInterval(hourlyDataWithPro.length)}
        tick={{ fontSize: 9 }}
      />
      <YAxis
        yAxisId="left"
        stroke="#9CA3AF"
        domain={[0, 1]}
        ticks={[0, 0.25, 0.5, 0.75, 1]}
        width={40}
      />
      <Tooltip content={<SimpleTooltip />} />
      <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />

      {/* slab flag (0/1) */}
      <Area
        yAxisId="left"
        type="stepAfter"
        dataKey="slab_flag"
        stroke="#ef4444"
        fill="#ef4444"
        fillOpacity={0.12}
        name="Slab flag (0/1)"
      />

      {/* structure score */}
      <Line
        yAxisId="left"
        type="monotone"
        dataKey="S_snowpack_instability_v3"
        stroke="#3B82F6"
        strokeWidth={2.5}
        dot={false}
        name="Structure score S (0-1)"
      />
    </ComposedChart>
  </ResponsiveContainer>
</div>


      {/* V3.2: M Sub-Components */}
     <div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none p-4" style={{ background: 'rgba(10,10,10,0.95)' }}>
        <div className="flex items-center justify-between gap-3 mb-3">
          <h3 className="text-sm font-semibold text-white">
             (M) Meteorology Sub-Components
            <span className="text-gray-400 text-xs ml-2">• Loading + Wind Slab + Warming/Rain</span>
          </h3>
        </div>

        <ResponsiveContainer width="100%" height={280}>
          <AreaChart data={hourlyData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis 
              dataKey="dateStr" 
              stroke="#9CA3AF" 
              angle={0} 
              height={45} 
              interval={getXAxisInterval(hourlyData.length)} 
              tick={{ fontSize: 9 }} 
            />
            <YAxis 
              stroke="#9CA3AF" 
              domain={[0, 1]}
              ticks={[0, 0.25, 0.5, 0.75, 1.0]}
              style={{ fontSize: '11px' }} 
              width={34}
            />
            <Tooltip content={<SimpleTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />

            <Area 
              type="monotone" 
              dataKey="loading_snow_v3" 
              stackId="1"
              stroke="#3B82F6" 
              fill="#3B82F6" 
              fillOpacity={0.25} 
              name="Loading (Snow)" 
            />
            <Area 
              type="monotone" 
              dataKey="wind_slab_v3" 
              stackId="1"
              stroke="#10B981" 
              fill="#10B981" 
              fillOpacity={0.25} 
              name="Wind Slab" 
            />
            <Area 
              type="monotone" 
              dataKey="warming_rain_v3" 
              stackId="1"
              stroke="#F59E0B" 
              fill="#F59E0B" 
              fillOpacity={0.25} 
              name="Warming/Rain" 
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      
      

      {/* 1) MAIN RISK SCORE CHART */}
      <div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none p-4" style={{ background: 'rgba(10,10,10,0.95)' }}id="chart-main-risk">
        <div className="flex flex-col gap-3">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2">
            <h3 className="text-sm font-semibold text-white">
              Risk Score {' '}
              <span className="text-gray-400 text-xs">
                • {riskMode === 'hourly' ? 'Hourly (scrollable)' : 'Daily aggregation'}
                {' • hardness gate + thickness bell curve'}
              </span>
            </h3>

            <div className="flex items-center gap-1.5">
              {(['daily_max',  'hourly'] as RiskAggMode[]).map((m) => (
                <button
                  key={m}
                  onClick={() => setRiskMode(m)}
                  className={`px-2 py-[3px] text-[10px] rounded-full border transition
                    ${
                      riskMode === m
                        ? 'bg-orange-500/20 border-orange-500/40 text-orange-100'
                        : 'bg-white/5 border border-white/10 text-gray-300 hover:bg-white/10'
                    }`}
                >
                  {m === 'daily_max' ? 'Daily max' : 'Hourly'}
                </button>
              ))}
            </div>
          </div>

          <span className="text-[11px] text-gray-300 bg-white/5 border border-white/10 px-2 py-1 rounded-full tabular-nums w-fit">
            {filteredDailyForRange.length > 0 ? (
              <>
                {filteredDailyForRange[0]?.dateStr} → {filteredDailyForRange[filteredDailyForRange.length - 1]?.dateStr}
                <span className="text-gray-500"> • {filteredDailyForRange.length}d</span>
                {riskMode === 'hourly' ? <span className="text-gray-500"> • {filteredHourlyForRange.length}h</span> : null}
              </>
            ) : (
              'Loading...'
            )}
          </span>

          <div className="flex flex-wrap items-center justify-center gap-2">
            <input
              ref={startInputRef}
              type="date"
              value={currentStartKey}
              min={minDateKey}
              max={currentEndKey || maxDateKey}
              onChange={(e) => {
                const key = e.target.value
                const idx = dateKeyToIndex.get(key)
                if (idx === undefined) return
                if (idx <= safeEndIndex) setStartIndex(idx)
                else setStartIndex(safeEndIndex)
              }}
              className="sr-only"
            />

            <input
              ref={endInputRef}
              type="date"
              value={currentEndKey}
              min={currentStartKey || minDateKey}
              max={maxDateKey}
              onChange={(e) => {
                const key = e.target.value
                const idx = dateKeyToIndex.get(key)
                if (idx === undefined) return
                if (idx >= startIndex) setEndIndex(idx)
                else setEndIndex(startIndex)
              }}
              className="sr-only"
            />

            <button
              type="button"
              onClick={() => openPicker(startInputRef)}
              className="group flex items-center gap-2 px-3 py-1.5 rounded-full
                         bg-white/5 border border-white/10 hover:bg-white/10 hover:border-orange-500/40
                         transition shadow-sm"
            >
              <span className="text-[10px] text-gray-400">Start</span>
              <span className="text-[11px] text-gray-200 tabular-nums">{startLabel}</span>
              <span className="w-1.5 h-1.5 rounded-full bg-orange-400/80 opacity-70 group-hover:opacity-100" />
            </button>

            <button
              type="button"
              onClick={() => openPicker(endInputRef)}
              className="group flex items-center gap-2 px-3 py-1.5 rounded-full
                         bg-white/5 border border-white/10 hover:bg-white/10 hover:border-orange-500/40
                         transition shadow-sm"
            >
              <span className="text-[10px] text-gray-400">End</span>
              <span className="text-[11px] text-gray-200 tabular-nums">{endLabel}</span>
              <span className="w-1.5 h-1.5 rounded-full bg-orange-400/80 opacity-70 group-hover:opacity-100" />
            </button>

            <div className="flex flex-wrap items-center gap-1.5 ml-1">
              <button
                onClick={() => {
                  setStartIndex(0)
                  setEndIndex(maxIdx)
                }}
                className="px-2 py-[3px] text-[10px] rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 transition"
              >
                All
              </button>
              <button onClick={() => setRangeDays(7)} className="px-2 py-[3px] text-[10px] rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 transition">
                7d
              </button>
              <button onClick={() => setRangeDays(14)} className="px-2 py-[3px] text-[10px] rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 transition">
                14d
              </button>
              <button onClick={() => setRangeDays(30)} className="px-2 py-[3px] text-[10px] rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 transition">
                30d
              </button>
            </div>
          </div>
        </div>

        <svg width="0" height="0">
          <defs>
            <linearGradient id="riskStroke" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#fb923c" />
              <stop offset="50%" stopColor="#ef4444" />
              <stop offset="100%" stopColor="#f97316" />
            </linearGradient>

            <linearGradient id="riskFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#fb923c" stopOpacity="0.25" />
              <stop offset="100%" stopColor="#fb923c" stopOpacity="0" />
            </linearGradient>
          </defs>
        </svg>

        {riskMode !== 'hourly' ? (
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={filteredDailyForRange}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="dateStr" stroke="#9CA3AF" interval={0} angle={-45} textAnchor="end" height={60} tick={{ fontSize: 8 }} tickMargin={6} />
              <YAxis stroke="#9CA3AF" domain={[0, 100]} ticks={[0, 20, 40, 60, 80, 100]} style={{ fontSize: '11px' }} width={40} />
              <Tooltip content={<SimpleTooltip />} />
              <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
              <ReferenceLine y={20} stroke="#10B981" strokeDasharray="3 3" label="Low" />
              <ReferenceLine y={40} stroke="#FBBF24" strokeDasharray="3 3" label="Moderate" />
              <ReferenceLine y={60} stroke="#F97316" strokeDasharray="3 3" label="High" />
              <ReferenceLine y={80} stroke="#EF4444" strokeDasharray="3 3" label="Very High" />
              <Area type="monotone" dataKey={riskKey} stroke="none" fill="url(#riskFill)" fillOpacity={1} name="Risk Score" />
              <Line type="monotone" dataKey={riskKey} stroke="url(#riskStroke)" strokeWidth={3} dot={{ fill: '#f97316', r: 3 }} activeDot={{ r: 6 }} name="Risk Score" />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="overflow-x-auto w-full">
            <div style={{ width: hourlyWidth }}>
              <LineChart width={hourlyWidth} height={320} data={filteredHourlyForRange}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="dateTimeLabel" stroke="#9CA3AF" interval={Math.max(0, Math.floor(filteredHourlyForRange.length / 18))} tick={{ fontSize: 9 }} height={55} />
                <YAxis stroke="#9CA3AF" domain={[0, 100]} ticks={[0, 20, 40, 60, 80, 100]} style={{ fontSize: '10px' }} width={36} />
                <Tooltip content={<SimpleTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
                <ReferenceLine y={20} stroke="#10B981" strokeDasharray="3 3" />
                <ReferenceLine y={40} stroke="#FBBF24" strokeDasharray="3 3" />
                <ReferenceLine y={60} stroke="#F97316" strokeDasharray="3 3" />
                <ReferenceLine y={80} stroke="#EF4444" strokeDasharray="3 3" />
                <Line type="monotone" dataKey="risk_score_v3_0_100" stroke="url(#riskStroke)" strokeWidth={2.5} dot={false} name=" Risk Score (hourly)" />
              </LineChart>
            </div>
            <div className="mt-2 text-[11px] text-gray-500">
              Scroll horizontally → showing {filteredHourlyForRange.length} points • chart width: {hourlyWidth}px
            </div>
          </div>
        )}
      </div>

      {/* 2–5) Compact dashboard grid */}
<div className="backdrop-blur-xl border border-[rgba(100,180,220,0.1)] rounded-none p-4" style={{ background: 'rgba(10,10,10,0.95)' }}>
        {/* 2. SNOW DEPTH */}
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4" id="chart-snow-depth">
          <h3 className="text-sm font-semibold text-white mb-2">Snow Depth (cm)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={hourlyData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="dateStr" stroke="#9CA3AF" angle={0} height={45} interval={getXAxisInterval(hourlyData.length)} tick={{ fontSize: 9 }} />
              <YAxis stroke="#9CA3AF" style={{ fontSize: '11px' }} width={34} />
              <Tooltip content={<SimpleTooltip />} />
              <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
              <Area type="monotone" dataKey="hs_cm" stroke="#3B82F6" fill="#3B82F6" fillOpacity={0.25} strokeWidth={2} name="Snow Depth (cm)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* 3. TEMPERATURE */}
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4"id="chart-temperature">
          <h3 className="text-sm font-semibold text-white mb-2">Temperature (°C)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={hourlyData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="dateStr" stroke="#9CA3AF" angle={0} height={45} interval={getXAxisInterval(hourlyData.length)} tick={{ fontSize: 9 }} />
              <YAxis stroke="#9CA3AF" style={{ fontSize: '11px' }} width={34} />
              <Tooltip content={<SimpleTooltip />} />
              <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
              <ReferenceLine y={0} stroke="#6B7280" strokeDasharray="3 3" label="0°C" />
              <Line type="monotone" dataKey="temperature" stroke="#EF4444" strokeWidth={2} dot={false} name="Temperature (°C)" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* 4. WIND SPEED */}
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-white mb-2">Wind Speed (m/s)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <ComposedChart data={hourlyData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="dateStr" stroke="#9CA3AF" angle={0} height={45} interval={getXAxisInterval(hourlyData.length)} tick={{ fontSize: 9 }} />
              <YAxis stroke="#9CA3AF" style={{ fontSize: '11px' }} width={34} />
              <Tooltip content={<SimpleTooltip />} />
              <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
              <ReferenceLine y={15} stroke="#F97316" strokeDasharray="3 3" label="15" />
              <ReferenceLine y={25} stroke="#DC2626" strokeDasharray="3 3" label="25" />
              <Line type="monotone" dataKey="wind_speed" stroke="#6B7280" strokeWidth={2} dot={false} name="Wind Speed (m/s)" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        {/* 5. 24H SNOW CHANGE */}
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4"id="chart-snow-change">
          <h3 className="text-sm font-semibold text-white mb-2">24-Hour Snow Change (cm)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={hourlyData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="dateStr" stroke="#9CA3AF" angle={0} height={45} interval={getXAxisInterval(hourlyData.length)} tick={{ fontSize: 9 }} />
              <YAxis stroke="#9CA3AF" style={{ fontSize: '11px' }} width={34} />
              <Tooltip content={<SimpleTooltip />} />
              <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
              <ReferenceLine y={30} stroke="#F97316" strokeDasharray="3 3" label="30" />
              <ReferenceLine y={50} stroke="#DC2626" strokeDasharray="3 3" label="50" />
              <Bar dataKey="hs_change_24h" fill="#3B82F6" name="24h Change (cm)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      

      {/* 6. RISK COMPONENTS */}
      <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4">
        <div className="flex items-center justify-between gap-3 mb-2">
          <h3 className="text-sm font-semibold text-white">Risk Components Breakdown</h3>
          <span className="text-[11px] text-gray-400">stacked hourly</span>
        </div>

        <ResponsiveContainer width="100%" height={300}>
          <AreaChart data={hourlyData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="dateStr" stroke="#9CA3AF" angle={0} height={45} interval={getXAxisInterval(hourlyData.length)} tick={{ fontSize: 9 }} />
            <YAxis stroke="#9CA3AF" style={{ fontSize: '11px' }} width={34} />
            <Tooltip content={<SimpleTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, opacity: 0.9 }} />
            <Area type="monotone" dataKey="risk_structural" stackId="1" stroke="#3B82F6" fill="#3B82F6" fillOpacity={0.22} name="Structural" />
            <Area type="monotone" dataKey="risk_loading" stackId="1" stroke="#8B5CF6" fill="#8B5CF6" fillOpacity={0.22} name="Loading" />
            <Area type="monotone" dataKey="risk_trigger" stackId="1" stroke="#F59E0B" fill="#F59E0B" fillOpacity={0.22} name="Trigger" />
            <Area type="monotone" dataKey="risk_terrain" stackId="1" stroke="#10B981" fill="#10B981" fillOpacity={0.22} name="Terrain" />
            <Area type="monotone" dataKey="risk_aspect" stackId="1" stroke="#EF4444" fill="#EF4444" fillOpacity={0.22} name="Aspect" />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* 7. LAYER STRUCTURE VISUALIZATION - SVG */}
      {layerVizData.length > 0 && (
        <div className="bg-[#0f172a]/95 backdrop-blur-xl border border-white/10 rounded-xl p-4">
          <div className="flex flex-col gap-2 mb-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                Snowpack Layer Structure
                <span className="text-gray-400 text-xs ml-2">• {layerVizData.length} timestamps</span>
              </h3>
            </div>

            {/* Legend */}
            <div className="flex flex-wrap gap-2 text-[10px]">
              {[
                ['PP', 'PP'],
                ['DF', 'DF'],
                ['RG', 'RG'],
                ['FC', 'FC'],
                ['DH', 'DH'],
                ['SH', 'SH'],
                ['MF(cr)', 'MFCR'],
                ['IF', 'IF'],
              ].map(([label, key]) => (
                <div key={key} className="flex items-center gap-1">
                  <div className="w-3 h-3 rounded" style={{ background: GRAIN_COLORS[key] }} />
                  <span className="text-gray-300">
                    {label}
                    {key === 'FC' || key === 'DH' || key === 'SH' ? ' (weak!)' : ''}
                  </span>
                </div>
              ))}
              <div className="ml-4 flex items-center gap-1">
                <div className="w-3 h-3 rounded bg-white/30" />
                <span className="text-gray-300">soft</span>
              </div>
              <div className="flex items-center gap-1">
                <div className="w-3 h-3 rounded bg-white/90" />
                <span className="text-gray-300">hard</span>
              </div>
              <div className="ml-4 flex items-center gap-1">
                <div className="w-3 h-3 rounded" style={{ background: '#f59e0b' }} />
                <span className="text-gray-300">weak marker</span>
              </div>
            </div>
          </div>

          <LayerProfileSVG 
            layerVizData={layerVizData} 
            layerScatterData={layerScatterData}
          />

          <div className="mt-2 text-[11px] text-gray-500">
            Scroll horizontally → showing {layerVizData.length} profiles •
            <span className="text-orange-400 ml-1">
              {layerVizData.filter((d) => d.slab_present).length} with slab structure
            </span>
          </div>
        </div>
      )}
    </div>

    
  )
}