// @ts-nocheck
"use client"

import { useEffect, useRef, useState } from "react"
import maplibregl from "maplibre-gl"
import "maplibre-gl/dist/maplibre-gl.css"
import { RotateCw, RotateCcw } from "lucide-react"

type Props = {
  selectedPoint: [number, number] | null // [lat, lng]
}

export default function StationTerrain3D({ selectedPoint }: Props) {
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
        map.addLayer({
          id: "sky",
          type: "sky",
          paint: {
            "sky-type": "atmosphere",
            "sky-atmosphere-sun": [0.0, 0.0],
            "sky-atmosphere-sun-intensity": 15,
          },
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

    return () => {
      if (orbitRafRef.current) cancelAnimationFrame(orbitRafRef.current)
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
