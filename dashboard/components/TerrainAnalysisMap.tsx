'use client'

import React, { useEffect, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'

interface Peak {
  lat: number
  lon: number
  elevation: number
  slope: number
  rank: number
}

// 🔹 3km grid için nokta tipi
interface GridPoint {
  lat: number
  lon: number
  elevation: number
}

interface TerrainAnalysisMapProps {
  selectedPoint: { lat: number; lon: number } | null
  highestPeaks: Peak[]
  elevationGrid?: GridPoint[]   // 🔹 YENİ
  onMapClick?: (lat: number, lon: number) => void
  showLabels?: boolean
}


export default function TerrainAnalysisMap({ 
  selectedPoint, 
  highestPeaks, 
  elevationGrid = [],
  onMapClick,
  showLabels = true 
}: TerrainAnalysisMapProps) {
  const mapRef = useRef<any>(null)
  const mapInstanceRef = useRef<any>(null)
  const markersRef = useRef<any[]>([])
  const heatLayerRef = useRef<any>(null)
  const [heatLoaded, setHeatLoaded] = useState(false)

  // Load leaflet.heat
  useEffect(() => {
    const script = document.createElement('script')
    script.src = 'https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js'
    script.async = true
    script.onload = () => {
      console.log('✅ Leaflet.heat loaded')
      setHeatLoaded(true)
    }
    script.onerror = () => {
      console.error('❌ Failed to load leaflet.heat')
    }
    document.head.appendChild(script)

    return () => {
      try {
        document.head.removeChild(script)
      } catch (e) {}
    }
  }, [])

  // Map initialization
  useEffect(() => {
    if (typeof window === 'undefined' || mapInstanceRef.current) return

    import('leaflet').then((L) => {
      if (!mapRef.current || mapRef.current._leaflet_id) return

      const map = L.map(mapRef.current).setView([39.0, 35.0], 7)

      L.tileLayer(`https://api.maptiler.com/maps/topo-v2/256/{z}/{x}/{y}.png?key=${process.env.NEXT_PUBLIC_MAPTILER_KEY}`, {
        attribution: '&copy; MapTiler &copy; OpenStreetMap contributors',
        maxZoom: 17
      }).addTo(map)

      if (onMapClick) {
        map.on('click', (e: any) => {
          onMapClick(e.latlng.lat, e.latlng.lng)
        })
      }

      mapInstanceRef.current = map
    })

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove()
        mapInstanceRef.current = null
      }
    }
  }, [])

  // Update markers + heatmap
  useEffect(() => {
    if (!mapInstanceRef.current || !selectedPoint || !heatLoaded) return

    import('leaflet').then((L) => {
      // Eski layer'ları temizle
      if (heatLayerRef.current) {
        heatLayerRef.current.remove()
        heatLayerRef.current = null
      }
      markersRef.current.forEach(marker => marker.remove())
      markersRef.current = []

      const map = mapInstanceRef.current

      // HEATMAP: highestPeaks verilerinden oluştur
            // HEATMAP: Önce full grid varsa onu kullan, yoksa highestPeaks'e düş
      if (elevationGrid && elevationGrid.length > 0) {
        const minElev = Math.min(...elevationGrid.map(p => p.elevation))
        const maxElev = Math.max(...elevationGrid.map(p => p.elevation))

        const heatData = elevationGrid.map(point => {
          const normalized = (point.elevation - minElev) / ((maxElev - minElev) || 1)
          return [point.lat, point.lon, normalized]
        })

        console.log('🔥 Creating heatmap from FULL GRID with', heatData.length, 'points')

        try {
          const heatLayer = (L as any).heatLayer(heatData, {
            radius: 30,
            blur: 25,
            maxZoom: 17,
            max: 1.0,
            gradient: {
              0.0: '#020617',  // çok alçak → koyu
              0.3: '#22d3ee',  // turkuaz
              0.6: '#facc15',  // sarı
              0.8: '#fb923c',  // turuncu
              1.0: '#ef4444',  // kırmızı (yüksek)
            }
          }).addTo(map)

          heatLayerRef.current = heatLayer
          console.log('✅ Heatmap added from elevationGrid!')
        } catch (error) {
          console.error('❌ Heatmap error (grid):', error)
        }
      } else if (highestPeaks && highestPeaks.length > 0) {
        const minElev = Math.min(...highestPeaks.map(p => p.elevation))
        const maxElev = Math.max(...highestPeaks.map(p => p.elevation))

        const heatData = highestPeaks.map(peak => {
          const normalized = (peak.elevation - minElev) / ((maxElev - minElev) || 1)
          return [peak.lat, peak.lon, normalized]
        })

        console.log('🔥 Creating heatmap from HIGHEST PEAKS with', heatData.length, 'points')

        try {
          const heatLayer = (L as any).heatLayer(heatData, {
            radius: 35,
            blur: 28,
            maxZoom: 17,
            max: 1.0,
          }).addTo(map)

          heatLayerRef.current = heatLayer
          console.log('✅ Heatmap added from peaks!')
        } catch (error) {
          console.error('❌ Heatmap error (peaks):', error)
        }
      }


      // 3km tarama çemberi
            // 🟦 Tarama alanı: 3km x 3km kare grid'i göster
      const RADIUS_KM = 10
      const deltaDeg = RADIUS_KM / 111 // elevationApi ile aynı approx: 111km ≈ 1° 

      // Kare bounds (merkezin etrafında 3km)
      const southWest: [number, number] = [
        selectedPoint.lat - deltaDeg,
        selectedPoint.lon - deltaDeg,
      ]
      const northEast: [number, number] = [
        selectedPoint.lat + deltaDeg,
        selectedPoint.lon + deltaDeg,
      ]

      const scanRect = L.rectangle([southWest, northEast], {
        color: '#3b82f6',
        weight: 2,
        dashArray: '8, 6',
        fill: true,
        fillOpacity: 0.15,
      }).addTo(map)

      scanRect.bindPopup(`
        <div style="padding: 6px;">
          <strong style="color: #3b82f6;">🔍 Scan Area (Grid)</strong><br>
          <span style="font-size: 12px;">~${(RADIUS_KM * 2).toFixed(1)} km × ${(RADIUS_KM * 2).toFixed(1)} km</span><br>
          <span style="font-size: 11px;">Scanned: ${elevationGrid && elevationGrid.length ? elevationGrid.length : 225} points</span><br>
          <span style="font-size: 11px;">Found: ${highestPeaks.length} peaks</span>
        </div>
      `)

      markersRef.current.push(scanRect)



      // Kırmızı merkez nokta
      const mainMarker = L.circleMarker([selectedPoint.lat, selectedPoint.lon], {
        radius: 12,
        fillColor: '#ef4444',
        color: '#fff',
        weight: 3,
        opacity: 1,
        fillOpacity: 0.9
      }).addTo(map)

      mainMarker.bindPopup(`
        <div style="padding: 4px;">
          <strong style="color: #ef4444;">📍 Selected Point</strong><br>
          <span style="font-size: 11px;">${selectedPoint.lat.toFixed(4)}°N, ${selectedPoint.lon.toFixed(4)}°E</span>
        </div>
      `).openPopup()

      markersRef.current.push(mainMarker)

      // En yüksek zirveler (sarı-turuncu marker'lar)
      if (highestPeaks && highestPeaks.length > 0) {
        highestPeaks.forEach((peak) => {
          let color = '#fbbf24'
          let radius = 18
          
          if (peak.rank === 2) {
            color = '#fb923c'
            radius = 16
          } else if (peak.rank === 3) {
            color = '#fdba74'
            radius = 14
          } else if (peak.rank === 4) {
            color = '#fcd34d'
            radius = 13
          } else if (peak.rank === 5) {
            color = '#fde68a'
            radius = 12
          }

          const peakMarker = L.circleMarker([peak.lat, peak.lon], {
            radius: radius,
            fillColor: color,
            color: '#fff',
            weight: 3,
            opacity: 1,
            fillOpacity: 0.9
          }).addTo(map)

          peakMarker.bindPopup(`
            <div style="padding: 6px;">
              <strong style="color: ${color};">⛰️ Peak #${peak.rank}</strong><br>
              <span style="font-size: 13px; font-weight: bold; color: #333;">${peak.elevation}m</span><br>
              <span style="font-size: 11px; color: #666;">Slope: ${peak.slope}°</span><br>
              <span style="font-size: 10px; color: #999;">${peak.lat.toFixed(4)}°N, ${peak.lon.toFixed(4)}°E</span>
            </div>
          `)

          markersRef.current.push(peakMarker)
        })
      }

      map.setView([selectedPoint.lat, selectedPoint.lon], 11, { animate: true })
    })
    }, [selectedPoint, highestPeaks, elevationGrid, showLabels, heatLoaded])

  return <div ref={mapRef} style={{ height: '100%', width: '100%' }} />
}