'use client'

import React, { useEffect, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import { elevationApi, type ElevationPoint } from '@/lib/elevationApi'

interface StationPlannerMapProps {
  onMapClick: (lat: number, lon: number) => void
  selectedPoint: { lat: number; lon: number } | null
}

export default function StationPlannerMap({
  onMapClick,
  selectedPoint,
}: StationPlannerMapProps) {
  const mapRef = useRef<any>(null)
  const mapInstanceRef = useRef<any>(null)
  const leafletRef = useRef<any>(null)

  const gridLayerRef = useRef<any>(null)
  const markersRef = useRef<any[]>([])

  const [loading, setLoading] = useState(false)
  const [elevationData, setElevationData] = useState<ElevationPoint[]>([])

  // ✅ Ayarlar (buradan oynarsın)
  const SCAN_RADIUS_KM = 8      // ← 3 yerine daha büyük alan
  const GRID_RESOLUTION = 35    // ← grid sıkılığı (25/35/45 deneyebilirsin)
  const VIEW_ZOOM = 11          // ← alan büyüyünce 12 çok yakın kalabilir

  // =========================
  // MAP INITIALIZATION
  // =========================
  useEffect(() => {
    if (typeof window === 'undefined' || mapInstanceRef.current) return

    ;(async () => {
      const L = await import('leaflet')
      leafletRef.current = L

      if (!mapRef.current) return

      const map = L.map(mapRef.current).setView([39.0, 35.0], 7)

      L.tileLayer(`https://api.maptiler.com/maps/topo-v2/256/{z}/{x}/{y}.png?key=${process.env.NEXT_PUBLIC_MAPTILER_KEY}`, {
        attribution: '&copy; MapTiler &copy; OpenStreetMap contributors',
        maxZoom: 17,
      }).addTo(map)

      map.on('click', (e: any) => {
        onMapClick(e.latlng.lat, e.latlng.lng)
      })

      mapInstanceRef.current = map
      console.log('✅ Leaflet ready.')
    })()

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove()
        mapInstanceRef.current = null
      }
    }
  }, [onMapClick])

  // =========================
  // FETCH ELEVATION GRID
  // =========================
  useEffect(() => {
    if (!selectedPoint) return

    const fetchElevation = async () => {
      setLoading(true)
      try {
        // ✅ daha büyük alan + daha sık grid
        const data = await elevationApi.getElevationGrid(
          selectedPoint.lat,
          selectedPoint.lon,
          SCAN_RADIUS_KM,
          GRID_RESOLUTION
        )
        setElevationData(data)
      } catch (err) {
        console.error('❌ Elevation error:', err)
      } finally {
        setLoading(false)
      }
    }

    fetchElevation()
  }, [selectedPoint])

  // =========================
  // DRAW CIRCLE GRID
  // =========================
  useEffect(() => {
    const map = mapInstanceRef.current
    const L = leafletRef.current
    if (!map || !L || !selectedPoint || elevationData.length === 0) return

    // temizle
    if (gridLayerRef.current) {
      gridLayerRef.current.remove()
      gridLayerRef.current = null
    }
    markersRef.current.forEach((m) => m.remove())
    markersRef.current = []

    const minElev = Math.min(...elevationData.map((p) => p.elevation))
    const maxElev = Math.max(...elevationData.map((p) => p.elevation))
    const denom = maxElev - minElev || 1

    // basit ramp
    const colorRamp = (t: number) => {
      if (t < 0.20) return '#22d3ee'
      if (t < 0.45) return '#22c55e'
      if (t < 0.70) return '#facc15'
      return '#ef4444'
    }

    // ✅ circle radius: zoom'a göre ayarla
    const computeDotRadius = (zoom: number) => {
      // zoom 8-15 arası için mantıklı değerler
      if (zoom <= 9) return 3
      if (zoom <= 11) return 4
      if (zoom <= 13) return 5
      return 6
    }

    const layer = L.layerGroup()

    const renderDots = () => {
      layer.clearLayers()
      const z = map.getZoom()
      const r = computeDotRadius(z)

      elevationData.forEach((p) => {
        const t = (p.elevation - minElev) / denom
        const c = colorRamp(Math.max(0, Math.min(1, t)))

        const dot = L.circleMarker([p.lat, p.lon], {
          radius: r,
          fillColor: c,
          color: 'rgba(255,255,255,0.28)',
          weight: 1,
          fillOpacity: 0.85,
          opacity: 0.6,
        })

        layer.addLayer(dot)
      })
    }

    renderDots()
    layer.addTo(map)
    gridLayerRef.current = layer

    // zoom değişince dot radius güncelle
    const onZoomEnd = () => renderDots()
    map.on('zoomend', onZoomEnd)

    // Merkez marker
    const centerMarker = L.circleMarker([selectedPoint.lat, selectedPoint.lon], {
      radius: 10,
      fillColor: '#ef4444',
      color: '#fff',
      weight: 2,
      fillOpacity: 0.95,
    }).addTo(map)
    markersRef.current.push(centerMarker)

    // ✅ Tarama çemberi: daha büyük alanı göstermek için radius'u km’den metreye
    const scanCircle = L.circle([selectedPoint.lat, selectedPoint.lon], {
      radius: SCAN_RADIUS_KM * 1000,
      color: '#3b82f6',
      weight: 2,
      dashArray: '10,6',
      fillOpacity: 0,
    }).addTo(map)
    markersRef.current.push(scanCircle)

    // view
    map.setView([selectedPoint.lat, selectedPoint.lon], VIEW_ZOOM)

    return () => {
      map.off('zoomend', onZoomEnd)
    }
  }, [selectedPoint, elevationData])

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <div ref={mapRef} style={{ width: '100%', height: '100%' }} />

      {loading && (
        <div
          style={{
            position: 'absolute',
            top: 10,
            right: 10,
            background: 'rgba(0,0,0,0.7)',
            color: '#fff',
            padding: '6px 10px',
            borderRadius: 6,
            fontSize: 12,
          }}
        >
          🔄 Analyzing terrain...
        </div>
      )}
    </div>
  )
}
