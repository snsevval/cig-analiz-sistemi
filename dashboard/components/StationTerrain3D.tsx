// @ts-nocheck
"use client"

import { useEffect, useRef, useState } from "react"
import maplibregl from "maplibre-gl"
import "maplibre-gl/dist/maplibre-gl.css"
import { RotateCw, RotateCcw, X } from "lucide-react"
import { slopeFrom, aspectName } from "@/lib/terrainRgb"

type Props = {
  selectedPoint: [number, number] | null // [lat, lng]
  scanBounds?: [[number, number], [number, number]] | null // [[güney, batı], [kuzey, doğu]]
}

type Pick = { id: number; lat: number; lon: number; elev: number; slope: number; aspect: number }
const MAX_PICKS = 8

export default function StationTerrain3D({ selectedPoint, scanBounds }: Props) {
  const [picks, setPicks] = useState<Pick[]>([])
  const pickMarkersRef = useRef<Map<number, maplibregl.Marker>>(new Map())
  const pickIdRef = useRef(0)
  const scanRef = useRef(scanBounds)
  scanRef.current = scanBounds
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)

  // Orbit control
  const orbitRafRef = useRef<number | null>(null)
  const orbitCenterRef = useRef<[number, number] | null>(null) // [lng, lat]
  const orbitDirRef = useRef<1 | -1>(1) // 1: right (cw), -1: left (ccw)
  const [isOrbiting, setIsOrbiting] = useState(false)

  // Speed (deg per frame). 0.12 ~ yavaş, 0.2 ~ orta
  const ORBIT_SPEED = 0.12

  // Layer IDs
  const SELECTED_SOURCE_ID = "selected-point"
  const SELECTED_CIRCLE_LAYER_ID = "selected-point-circle"
  const SELECTED_GLOW_LAYER_ID = "selected-point-glow"

  // 1) Map init
  useEffect(() => {
    if (!containerRef.current) return
    if (mapRef.current) return

    const key = process.env.NEXT_PUBLIC_MAPTILER_KEY
    if (!key) {
      console.error("NEXT_PUBLIC_MAPTILER_KEY tanımlı değil!")
      return
    }

    const startCenter: [number, number] = [35, 39] // [lng, lat]

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: `https://api.maptiler.com/maps/hybrid/style.json?key=${key}`,
      center: startCenter,
      zoom: 5,
      pitch: 0,
      bearing: 0,
      antialias: true,
    })

    mapRef.current = map

    map.on("load", () => {
      map.addSource("terrainSource", {
        type: "raster-dem",
        url: `https://api.maptiler.com/tiles/terrain-rgb-v2/tiles.json?key=${key}`,
        tileSize: 256,
      })
      map.setTerrain({ source: "terrainSource", exaggeration: 1.6 })

      try {
        ;(map as any).setSky?.({
          "sky-color": "#7fb3e6",
          "horizon-color": "#dbe9f6",
          "fog-color": "#dbe9f6",
          "sky-horizon-blend": 0.6,
          "horizon-fog-blend": 0.5,
          "fog-ground-blend": 0.85,
        })
      } catch {}

      if (!map.getSource(SELECTED_SOURCE_ID)) {
        map.addSource(SELECTED_SOURCE_ID, {
          type: "geojson",
          data: { type: "FeatureCollection", features: [] },
        })
      }

      if (!map.getLayer(SELECTED_GLOW_LAYER_ID)) {
        map.addLayer({
          id: SELECTED_GLOW_LAYER_ID,
          type: "circle",
          source: SELECTED_SOURCE_ID,
          paint: {
            "circle-radius": 18,
            "circle-color": "#22c55e",
            "circle-opacity": 0.25,
            "circle-blur": 0.9,
          },
        })
      }

      if (!map.getLayer(SELECTED_CIRCLE_LAYER_ID)) {
        map.addLayer({
          id: SELECTED_CIRCLE_LAYER_ID,
          type: "circle",
          source: SELECTED_SOURCE_ID,
          paint: {
            "circle-radius": 9,
            "circle-color": "#22c55e",
            "circle-stroke-width": 3,
            "circle-stroke-color": "#ffffff",
            "circle-opacity": 0.95,
          },
        })
      }
    })

    map.on("load", () => {
      map.addSource("scan-area", { type: "geojson", data: scanGeo(scanRef.current) })
      map.addLayer({
        id: "scan-area-line",
        type: "line",
        source: "scan-area",
        paint: { "line-color": "#ffffff", "line-width": 2, "line-opacity": 0.85, "line-dasharray": [3, 2] },
      })
    })

    // Araziye tıklanan noktanın enlem/boylam/yükseklik/eğim bilgisi
    map.on("click", (e) => {
      const terrain = (map as any).terrain
      if (!terrain) return
      const ex = terrain.exaggeration || 1
      const elevAt = (lat: number, lon: number) =>
        terrain.getElevationForLngLatZoom(new maplibregl.LngLat(lon, lat), (map as any).transform.tileZoom) / ex
      const { lat, lng } = e.lngLat
      const { slope, aspect } = slopeFrom(elevAt, lat, lng)
      const id = ++pickIdRef.current
      const pick: Pick = { id, lat, lon: lng, elev: elevAt(lat, lng), slope, aspect }

      const el = document.createElement("div")
      el.className = "terrain-pick"
      el.textContent = String(id)
      const marker = new maplibregl.Marker({ element: el }).setLngLat([lng, lat]).addTo(map)
      pickMarkersRef.current.set(id, marker)

      setPicks(prev => {
        const next = [pick, ...prev]
        for (const old of next.slice(MAX_PICKS)) {
          pickMarkersRef.current.get(old.id)?.remove()
          pickMarkersRef.current.delete(old.id)
        }
        return next.slice(0, MAX_PICKS)
      })
    })

    return () => {
      if (orbitRafRef.current) cancelAnimationFrame(orbitRafRef.current)
      pickMarkersRef.current.forEach(m => m.remove())
      pickMarkersRef.current.clear()
      map.remove()
      mapRef.current = null
    }
  }, [])

  // 2) selectedPoint update -> flyTo + source update
  useEffect(() => {
    const map = mapRef.current
    if (!map || !selectedPoint) return

    const [lat, lng] = selectedPoint
    const center: [number, number] = [lng, lat]
    orbitCenterRef.current = center

    map.flyTo({
      center,
      zoom: 13,
      pitch: 75,
      bearing: 120,
      duration: 1200,
      essential: true,
    })

    const src = map.getSource(SELECTED_SOURCE_ID) as any
    src?.setData?.({
      type: "FeatureCollection",
      features: [{ type: "Feature", geometry: { type: "Point", coordinates: center }, properties: {} }],
    })
  }, [selectedPoint])

  // Tarama alanı çerçevesi
  useEffect(() => {
    const src = mapRef.current?.getSource("scan-area") as any
    src?.setData?.(scanGeo(scanBounds))
  }, [scanBounds])

  const clearPicks = () => {
    pickMarkersRef.current.forEach(m => m.remove())
    pickMarkersRef.current.clear()
    setPicks([])
  }

  // 3) Orbit loop (only while isOrbiting=true)
  useEffect(() => {
    const map = mapRef.current
    if (!map) return

    if (!isOrbiting) {
      if (orbitRafRef.current) cancelAnimationFrame(orbitRafRef.current)
      orbitRafRef.current = null
      return
    }

    const tick = () => {
      const center = orbitCenterRef.current
      if (!center) {
        orbitRafRef.current = requestAnimationFrame(tick)
        return
      }

      const dir = orbitDirRef.current
      const nextBearing = (map.getBearing() + dir * ORBIT_SPEED) % 360

      map.easeTo({
        center,
        bearing: nextBearing,
        duration: 0,
        easing: (t) => t,
      })

      orbitRafRef.current = requestAnimationFrame(tick)
    }

    orbitRafRef.current = requestAnimationFrame(tick)

    return () => {
      if (orbitRafRef.current) cancelAnimationFrame(orbitRafRef.current)
      orbitRafRef.current = null
    }
  }, [isOrbiting])

  // helpers: press-hold start/stop
  const startOrbit = (dir: 1 | -1) => {
    orbitDirRef.current = dir
    setIsOrbiting(true)
  }
  const stopOrbit = () => setIsOrbiting(false)

  const orbitDisabled = !selectedPoint

  return (
    <div className="relative w-full h-full bg-slate-900">
      <div ref={containerRef} className="w-full h-full" />

      {/* Press & hold orbit controls */}
      <div className="absolute top-6 right-6 z-10 flex flex-col gap-2">
        {/* Left (CCW) */}
        <button
          disabled={orbitDisabled}
          onMouseDown={() => startOrbit(-1)}
          onMouseUp={stopOrbit}
          onMouseLeave={stopOrbit}
          onTouchStart={() => startOrbit(-1)}
          onTouchEnd={stopOrbit}
          className={[
            "flex items-center justify-center w-12 h-12 rounded-lg backdrop-blur-xl border transition-all shadow-lg",
            orbitDisabled
              ? "bg-white/5 border-white/10 text-gray-500 cursor-not-allowed opacity-60"
              : isOrbiting && orbitDirRef.current === -1
                ? "bg-cyan-500/20 border-cyan-500/50 text-cyan-300"
                : "bg-white/10 border-white/20 text-gray-300 hover:bg-white/20",
          ].join(" ")}
          title="Basılı tut: sola döndür"
        >
          <RotateCcw size={18} />
        </button>

        {/* Right (CW) */}
        <button
          disabled={orbitDisabled}
          onMouseDown={() => startOrbit(1)}
          onMouseUp={stopOrbit}
          onMouseLeave={stopOrbit}
          onTouchStart={() => startOrbit(1)}
          onTouchEnd={stopOrbit}
          className={[
            "flex items-center justify-center w-12 h-12 rounded-lg backdrop-blur-xl border transition-all shadow-lg",
            orbitDisabled
              ? "bg-white/5 border-white/10 text-gray-500 cursor-not-allowed opacity-60"
              : isOrbiting && orbitDirRef.current === 1
                ? "bg-cyan-500/20 border-cyan-500/50 text-cyan-300"
                : "bg-white/10 border-white/20 text-gray-300 hover:bg-white/20",
          ].join(" ")}
          title="Basılı tut: sağa döndür"
        >
          <RotateCw size={18} />
        </button>
      </div>

      {selectedPoint && (
        <div className="absolute bottom-6 left-4 z-10 w-80 rounded-xl bg-slate-950/85 border border-slate-700 backdrop-blur text-slate-200 shadow-xl">
          {picks.length === 0 ? (
            <div className="px-3 py-2 text-[12px] text-slate-300">
              Araziye tıkla: enlem, boylam, yükseklik ve eğim burada görünür.
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between px-3 pt-2 pb-1">
                <span className="text-[12px] font-semibold">Seçilen noktalar</span>
                <button onClick={clearPicks} className="text-slate-400 hover:text-white" title="Temizle">
                  <X size={14} />
                </button>
              </div>
              <table className="w-full text-[11px] font-mono">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-left pl-3 font-normal">#</th>
                    <th className="text-left font-normal">Enlem</th>
                    <th className="text-left font-normal">Boylam</th>
                    <th className="text-right font-normal">Yük.</th>
                    <th className="text-right pr-3 font-normal">Eğim</th>
                  </tr>
                </thead>
                <tbody>
                  {picks.map(p => (
                    <tr key={p.id} className="border-t border-slate-800">
                      <td className="pl-3 py-1 text-cyan-300">{p.id}</td>
                      <td>{p.lat.toFixed(4)}°</td>
                      <td>{p.lon.toFixed(4)}°</td>
                      <td className="text-right">{isFinite(p.elev) ? Math.round(p.elev) : "—"} m</td>
                      <td className="text-right pr-3">
                        {isFinite(p.slope) ? `${p.slope.toFixed(0)}°` : "—"}
                        <span className="text-slate-400"> {aspectName(p.aspect)}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}

      {!selectedPoint && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="px-4 py-2 rounded-2xl bg-slate-950/80 border border-slate-700 text-[11px] text-slate-300">
            3D araziyi görmek için soldaki haritadan bir nokta seç.
          </div>
        </div>
      )}
    </div>
  )
}

function scanGeo(b?: [[number, number], [number, number]] | null) {
  if (!b) return { type: "FeatureCollection", features: [] }
  const [[s, w], [n, e]] = b
  return {
    type: "Feature",
    properties: {},
    geometry: { type: "LineString", coordinates: [[w, s], [e, s], [e, n], [w, n], [w, s]] },
  }
}
