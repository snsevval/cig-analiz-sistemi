'use client'

import React, { useEffect, useRef } from 'react'
import 'leaflet/dist/leaflet.css'

interface Peak {
  lat: number
  lon: number
  elevation: number
  slope: number
  rank: number
}

interface ScanOverlay {
  bounds: [[number, number], [number, number]]
  imageUrl: string
  minElev: number
  maxElev: number
}

interface TerrainAnalysisMapProps {
  selectedPoint: { lat: number; lon: number } | null
  highestPeaks: Peak[]
  scan?: ScanOverlay
  onMapClick?: (lat: number, lon: number) => void
}

export default function TerrainAnalysisMap({
  selectedPoint,
  highestPeaks,
  scan,
  onMapClick,
}: TerrainAnalysisMapProps) {
  const mapRef = useRef<HTMLDivElement | null>(null)
  const mapInstanceRef = useRef<any>(null)
  const layersRef = useRef<any[]>([])
  const pointRef = useRef<any>(null)
  const clickRef = useRef(onMapClick)
  clickRef.current = onMapClick
  const [ready, setReady] = React.useState(false)

  // Harita
  useEffect(() => {
    if (typeof window === 'undefined' || mapInstanceRef.current) return
    let cancelled = false

    import('leaflet').then((L) => {
      if (cancelled || !mapRef.current || (mapRef.current as any)._leaflet_id) return

      const map = L.map(mapRef.current, { zoomSnap: 0.25 }).setView([39.0, 35.0], 6)
      L.tileLayer(`https://api.maptiler.com/maps/topo-v2/256/{z}/{x}/{y}.png?key=${process.env.NEXT_PUBLIC_MAPTILER_KEY}`, {
        attribution: '&copy; MapTiler &copy; OpenStreetMap contributors',
        maxZoom: 17,
      }).addTo(map)

      // Tarama alanının içi dahil haritanın her yerine tıklanabilir
      map.on('click', (e: any) => clickRef.current?.(e.latlng.lat, e.latlng.lng))
      map.getContainer().style.cursor = 'crosshair'

      // Kap boyutu değişince (görünüm geçişleri) haritayı yeniden ölç
      const ro = new ResizeObserver(() => map.invalidateSize())
      ro.observe(mapRef.current)
      ;(map as any)._ro = ro

      mapInstanceRef.current = map
      setReady(true)
    })

    return () => {
      cancelled = true
      if (mapInstanceRef.current) {
        mapInstanceRef.current._ro?.disconnect()
        mapInstanceRef.current.remove()
        mapInstanceRef.current = null
      }
    }
  }, [])

  // Tarama alanı + tepeler
  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map || !ready) return

    import('leaflet').then((L) => {
      layersRef.current.forEach(l => l.remove())
      layersRef.current = []
      if (!scan) return

      const overlay = L.imageOverlay(scan.imageUrl, scan.bounds, {
        opacity: 0.55,
        interactive: false,
        className: 'scan-overlay',
      }).addTo(map)

      const outline = L.rectangle(scan.bounds, {
        color: '#ffffff',
        weight: 2,
        opacity: 0.9,
        fill: false,
        interactive: false,
      }).addTo(map)
      const outlineDark = L.rectangle(scan.bounds, {
        color: '#0f172a',
        weight: 1,
        opacity: 0.7,
        dashArray: '6 6',
        fill: false,
        interactive: false,
      }).addTo(map)

      layersRef.current.push(overlay, outline, outlineDark)

      highestPeaks.forEach((peak) => {
        const icon = L.divIcon({
          className: '',
          html: `<div class="peak-pin">${peak.rank}</div>`,
          iconSize: [22, 22],
          iconAnchor: [11, 11],
        })
        // Tepe işaretleri tıklamayı engellemesin: bilgi üzerine gelince görünür,
        // tıklama haritaya geçer ve o nokta seçilir.
        const m = L.marker([peak.lat, peak.lon], { icon, keyboard: false })
          .bindTooltip(
            `<b>Tepe ${peak.rank}</b> · ${peak.elevation} m · eğim ${peak.slope}°<br>` +
            `<span style="opacity:.7">${peak.lat.toFixed(4)}°, ${peak.lon.toFixed(4)}°</span>`,
            { direction: 'top', offset: [0, -10] },
          )
          .on('click', (e: any) => {
            L.DomEvent.stop(e)
            clickRef.current?.(peak.lat, peak.lon)
          })
          .addTo(map)
        layersRef.current.push(m)
      })

      // Taranan alana yaklaş: kare ekranı dolduracak kadar
      const b = L.latLngBounds(scan.bounds)
      const zoomIn = () => {
        map.invalidateSize()
        const size = map.getSize()
        if (size.x < 50 || size.y < 50) return requestAnimationFrame(zoomIn) // henüz boyutlanmadı
        const firstView = map.getZoom() < 8
        if (firstView) map.fitBounds(b, { padding: [24, 24], animate: false })
        else map.flyToBounds(b, { padding: [24, 24], duration: 0.8 })
      }
      requestAnimationFrame(zoomIn)
    })
  }, [scan, highestPeaks, ready])

  // Seçilen nokta (veri gelmeden de hemen görünsün)
  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map || !ready) return
    import('leaflet').then((L) => {
      pointRef.current?.remove()
      pointRef.current = null
      if (!selectedPoint) return
      pointRef.current = L.circleMarker([selectedPoint.lat, selectedPoint.lon], {
        radius: 7,
        fillColor: '#ef4444',
        color: '#fff',
        weight: 2.5,
        fillOpacity: 1,
        interactive: false,
      }).addTo(map)
      const ll = L.latLng(selectedPoint.lat, selectedPoint.lon)
      // Veri gelince zaten alana yaklaşılıyor; nokta ekran dışındaysa şimdiden oraya kay
      if (!map.getBounds().contains(ll)) map.panTo(ll, { animate: true })
    })
  }, [selectedPoint, ready]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div style={{ height: '100%', width: '100%', position: 'relative' }}>
      <div ref={mapRef} style={{ height: '100%', width: '100%' }} />
      {scan && (
        <div className="absolute bottom-6 right-3 z-[800] glass-card rounded-lg px-3 py-2 pointer-events-none">
          <div className="text-[11px] text-gray-300 mb-1">Yükseklik (m)</div>
          <div
            style={{
              width: 150, height: 8, borderRadius: 4,
              background: 'linear-gradient(90deg,#2563eb,#22c55e 30%,#facc15 55%,#f97316 80%,#dc2626)',
            }}
          />
          <div className="flex justify-between text-[11px] text-gray-300 mt-1 font-mono">
            <span>{scan.minElev}</span>
            <span>{scan.maxElev}</span>
          </div>
        </div>
      )}
    </div>
  )
}
