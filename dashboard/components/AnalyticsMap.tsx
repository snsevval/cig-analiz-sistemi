'use client'

import React, { useEffect, useRef } from 'react'
import 'leaflet/dist/leaflet.css'

export interface Station {
  id: string
  name: string
  lat: number
  lon: number
  elevation: number
}

export interface AnalyticsMapProps {
  stations: Station[]
  selectedStation: Station
  onSelectStation: (station: Station) => void
}

export default function AnalyticsMap({ stations, selectedStation, onSelectStation }: AnalyticsMapProps) {
  const mapRef = useRef<any>(null)
  const mapInstanceRef = useRef<any>(null)

  useEffect(() => {
    if (typeof window === 'undefined' || mapInstanceRef.current) return

  import('leaflet').then((L) => {
      if (!mapRef.current) return 

      // Eğer map zaten varsa, temizle
      if (mapRef.current._leaflet_id) {
        return
      }

      // Harita oluştur
      const map = L.map(mapRef.current).setView([39.0, 35.0], 6)

      // Topografik tile layer
      L.tileLayer(`https://api.maptiler.com/maps/topo-v2/256/{z}/{x}/{y}.png?key=${process.env.NEXT_PUBLIC_MAPTILER_KEY}`, {
        attribution: '&copy; MapTiler &copy; OpenStreetMap contributors',
        maxZoom: 17
      }).addTo(map)

      // Professional animated marker with glow effect
      const createIcon = (isSelected: boolean, stationName: string) => {
        const normalMarker = `
          <div class="marker-container" style="position: relative; width: 48px; height: 48px;">
            <!-- Pulse rings -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 40px;
              height: 40px;
              background: radial-gradient(circle, rgba(6, 182, 212, 0.4) 0%, transparent 70%);
              border-radius: 50%;
              animation: pulse 2s infinite;
            "></div>
            
            <!-- Glow effect -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 32px;
              height: 32px;
              background: radial-gradient(circle, rgba(6, 182, 212, 0.6) 0%, transparent 70%);
              border-radius: 50%;
              filter: blur(4px);
            "></div>
            
            <!-- Main marker circle -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 24px;
              height: 24px;
              background: linear-gradient(135deg, #06b6d4 0%, #0891b2 100%);
              border: 3px solid rgba(255, 255, 255, 0.9);
              border-radius: 50%;
              box-shadow: 
                0 4px 12px rgba(6, 182, 212, 0.4),
                0 0 0 2px rgba(6, 182, 212, 0.2),
                inset 0 -2px 4px rgba(0, 0, 0, 0.2);
              cursor: pointer;
              transition: all 0.3s ease;
            "></div>
            
            <!-- Inner dot -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 8px;
              height: 8px;
              background: white;
              border-radius: 50%;
              box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
            "></div>
          </div>
          
          <style>
            @keyframes pulse {
              0%, 100% {
                transform: translate(-50%, -50%) scale(1);
                opacity: 0.6;
              }
              50% {
                transform: translate(-50%, -50%) scale(1.4);
                opacity: 0;
              }
            }
            
            .marker-container:hover > div:nth-child(3) {
              transform: translate(-50%, -50%) scale(1.15);
              box-shadow: 
                0 6px 20px rgba(6, 182, 212, 0.6),
                0 0 0 4px rgba(6, 182, 212, 0.3),
                inset 0 -2px 4px rgba(0, 0, 0, 0.2);
            }
          </style>
        `

        const selectedMarker = `
          <div class="marker-container-selected" style="position: relative; width: 64px; height: 64px;">
            <!-- Large pulse rings -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 56px;
              height: 56px;
              background: radial-gradient(circle, rgba(59, 130, 246, 0.5) 0%, transparent 70%);
              border-radius: 50%;
              animation: pulse-selected 1.5s infinite;
            "></div>
            
            <!-- Secondary pulse -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 48px;
              height: 48px;
              background: radial-gradient(circle, rgba(6, 182, 212, 0.6) 0%, transparent 70%);
              border-radius: 50%;
              animation: pulse-selected 1.5s infinite 0.3s;
            "></div>
            
            <!-- Glow effect -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 40px;
              height: 40px;
              background: radial-gradient(circle, rgba(59, 130, 246, 0.8) 0%, rgba(6, 182, 212, 0.4) 50%, transparent 70%);
              border-radius: 50%;
              filter: blur(6px);
              animation: glow 2s infinite;
            "></div>
            
            <!-- Main marker circle -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 36px;
              height: 36px;
              background: linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%);
              border: 4px solid rgba(255, 255, 255, 0.95);
              border-radius: 50%;
              box-shadow: 
                0 8px 24px rgba(59, 130, 246, 0.6),
                0 0 0 3px rgba(59, 130, 246, 0.3),
                inset 0 -3px 6px rgba(0, 0, 0, 0.2),
                inset 0 2px 4px rgba(255, 255, 255, 0.3);
              cursor: pointer;
              animation: bounce 0.6s ease-out;
            "></div>
            
            <!-- Inner dot with pulse -->
            <div style="
              position: absolute;
              top: 50%;
              left: 50%;
              transform: translate(-50%, -50%);
              width: 12px;
              height: 12px;
              background: white;
              border-radius: 50%;
              box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
              animation: pulse-dot 1s infinite;
            "></div>
            
            <!-- Station label -->
            <div style="
              position: absolute;
              top: -32px;
              left: 50%;
              transform: translateX(-50%);
              background: linear-gradient(135deg, rgba(30, 41, 59, 0.95) 0%, rgba(15, 23, 42, 0.95) 100%);
              color: white;
              padding: 4px 12px;
              border-radius: 8px;
              font-size: 11px;
              font-weight: 600;
              white-space: nowrap;
              border: 1px solid rgba(59, 130, 246, 0.3);
              box-shadow: 
                0 4px 12px rgba(0, 0, 0, 0.4),
                0 0 20px rgba(59, 130, 246, 0.2);
              animation: slideDown 0.4s ease-out;
            ">${stationName}</div>
          </div>
          
          <style>
            @keyframes pulse-selected {
              0%, 100% {
                transform: translate(-50%, -50%) scale(1);
                opacity: 0.7;
              }
              50% {
                transform: translate(-50%, -50%) scale(1.5);
                opacity: 0;
              }
            }
            
            @keyframes glow {
              0%, 100% {
                opacity: 0.6;
              }
              50% {
                opacity: 1;
              }
            }
            
            @keyframes bounce {
              0% {
                transform: translate(-50%, -50%) scale(0.5);
                opacity: 0;
              }
              50% {
                transform: translate(-50%, -50%) scale(1.1);
              }
              100% {
                transform: translate(-50%, -50%) scale(1);
                opacity: 1;
              }
            }
            
            @keyframes pulse-dot {
              0%, 100% {
                transform: translate(-50%, -50%) scale(1);
                opacity: 1;
              }
              50% {
                transform: translate(-50%, -50%) scale(1.3);
                opacity: 0.7;
              }
            }
            
            @keyframes slideDown {
              from {
                opacity: 0;
                transform: translateX(-50%) translateY(-8px);
              }
              to {
                opacity: 1;
                transform: translateX(-50%) translateY(0);
              }
            }
          </style>
        `

        return L.divIcon({
          html: isSelected ? selectedMarker : normalMarker,
          className: '',
          iconSize: isSelected ? [64, 64] : [48, 48],
          iconAnchor: isSelected ? [32, 32] : [24, 24],
        })
      }


      // Marker'ları ekle
      const markers: any[] = []
      stations.forEach((station) => {
        const marker = L.marker([station.lat, station.lon], {
          icon: createIcon(selectedStation.id === station.id, station.name)
        })
          .addTo(map)
          .bindPopup(`
            <div style="padding: 12px; font-family: system-ui, -apple-system, sans-serif;">
              <h3 style="font-weight: 700; font-size: 15px; margin-bottom: 8px; color: #1e293b;">${station.name}</h3>
              <div style="font-size: 12px; color: #64748b; line-height: 1.6;">
                <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 4px;">
                  <span style="font-weight: 600;"></span>
                  <span>${station.lat.toFixed(4)}°N, ${station.lon.toFixed(4)}°E</span>
                </div>
                <div style="display: flex; align-items: center; gap: 6px;">
                  <span style="font-weight: 600;"></span>
                  <span>${station.elevation}m elevation</span>
                </div>
              </div>
            </div>
          `)

        marker.on('click', () => {
          onSelectStation(station)
        })

        markers.push({ marker, station })
      })

      mapInstanceRef.current = { map, markers }
    })

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.map.remove()
        mapInstanceRef.current = null
      }
    }
  }, [])

  // Selected station değişince marker'ları güncelle
  useEffect(() => {
    if (!mapInstanceRef.current) return

    const { map, markers } = mapInstanceRef.current

    // Dinamik import
    import('leaflet').then((L) => {
      markers.forEach(({ marker, station }: any) => {
          const isSelected = selectedStation.id === station.id

          const normalMarker = `
            <div class="marker-container" style="position: relative; width: 48px; height: 48px;">
              <!-- Pulse rings -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 40px;
                height: 40px;
                background: radial-gradient(circle, rgba(6, 182, 212, 0.4) 0%, transparent 70%);
                border-radius: 50%;
                animation: pulse 2s infinite;
              "></div>
              
              <!-- Glow effect -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 32px;
                height: 32px;
                background: radial-gradient(circle, rgba(6, 182, 212, 0.6) 0%, transparent 70%);
                border-radius: 50%;
                filter: blur(4px);
              "></div>
              
              <!-- Main marker circle -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 24px;
                height: 24px;
                background: linear-gradient(135deg, #06b6d4 0%, #0891b2 100%);
                border: 3px solid rgba(255, 255, 255, 0.9);
                border-radius: 50%;
                box-shadow: 
                  0 4px 12px rgba(6, 182, 212, 0.4),
                  0 0 0 2px rgba(6, 182, 212, 0.2),
                  inset 0 -2px 4px rgba(0, 0, 0, 0.2);
                cursor: pointer;
                transition: all 0.3s ease;
              "></div>
              
              <!-- Inner dot -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 8px;
                height: 8px;
                background: white;
                border-radius: 50%;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
              "></div>
            </div>
            
            <style>
              @keyframes pulse {
                0%, 100% {
                  transform: translate(-50%, -50%) scale(1);
                  opacity: 0.6;
                }
                50% {
                  transform: translate(-50%, -50%) scale(1.4);
                  opacity: 0;
                }
              }
              
              .marker-container:hover > div:nth-child(3) {
                transform: translate(-50%, -50%) scale(1.15);
                box-shadow: 
                  0 6px 20px rgba(6, 182, 212, 0.6),
                  0 0 0 4px rgba(6, 182, 212, 0.3),
                  inset 0 -2px 4px rgba(0, 0, 0, 0.2);
              }
            </style>
          `

          const selectedMarker = `
            <div class="marker-container-selected" style="position: relative; width: 64px; height: 64px;">
              <!-- Large pulse rings -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 56px;
                height: 56px;
                background: radial-gradient(circle, rgba(59, 130, 246, 0.5) 0%, transparent 70%);
                border-radius: 50%;
                animation: pulse-selected 1.5s infinite;
              "></div>
              
              <!-- Secondary pulse -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 48px;
                height: 48px;
                background: radial-gradient(circle, rgba(6, 182, 212, 0.6) 0%, transparent 70%);
                border-radius: 50%;
                animation: pulse-selected 1.5s infinite 0.3s;
              "></div>
              
              <!-- Glow effect -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 40px;
                height: 40px;
                background: radial-gradient(circle, rgba(59, 130, 246, 0.8) 0%, rgba(6, 182, 212, 0.4) 50%, transparent 70%);
                border-radius: 50%;
                filter: blur(6px);
                animation: glow 2s infinite;
              "></div>
              
              <!-- Main marker circle -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 36px;
                height: 36px;
                background: linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%);
                border: 4px solid rgba(255, 255, 255, 0.95);
                border-radius: 50%;
                box-shadow: 
                  0 8px 24px rgba(59, 130, 246, 0.6),
                  0 0 0 3px rgba(59, 130, 246, 0.3),
                  inset 0 -3px 6px rgba(0, 0, 0, 0.2),
                  inset 0 2px 4px rgba(255, 255, 255, 0.3);
                cursor: pointer;
                animation: bounce 0.6s ease-out;
              "></div>
              
              <!-- Inner dot with pulse -->
              <div style="
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 12px;
                height: 12px;
                background: white;
                border-radius: 50%;
                box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
                animation: pulse-dot 1s infinite;
              "></div>
              
              <!-- Station label -->
              <div style="
                position: absolute;
                top: -32px;
                left: 50%;
                transform: translateX(-50%);
                background: linear-gradient(135deg, rgba(30, 41, 59, 0.95) 0%, rgba(15, 23, 42, 0.95) 100%);
                color: white;
                padding: 4px 12px;
                border-radius: 8px;
                font-size: 11px;
                font-weight: 600;
                white-space: nowrap;
                border: 1px solid rgba(59, 130, 246, 0.3);
                box-shadow: 
                  0 4px 12px rgba(0, 0, 0, 0.4),
                  0 0 20px rgba(59, 130, 246, 0.2);
                animation: slideDown 0.4s ease-out;
              ">${station.name}</div>
            </div>
            
            <style>
              @keyframes pulse-selected {
                0%, 100% {
                  transform: translate(-50%, -50%) scale(1);
                  opacity: 0.7;
                }
                50% {
                  transform: translate(-50%, -50%) scale(1.5);
                  opacity: 0;
                }
              }
              
              @keyframes glow {
                0%, 100% {
                  opacity: 0.6;
                }
                50% {
                  opacity: 1;
                }
              }
              
              @keyframes bounce {
                0% {
                  transform: translate(-50%, -50%) scale(0.5);
                  opacity: 0;
                }
                50% {
                  transform: translate(-50%, -50%) scale(1.1);
                }
                100% {
                  transform: translate(-50%, -50%) scale(1);
                  opacity: 1;
                }
              }
              
              @keyframes pulse-dot {
                0%, 100% {
                  transform: translate(-50%, -50%) scale(1);
                  opacity: 1;
                }
                50% {
                  transform: translate(-50%, -50%) scale(1.3);
                  opacity: 0.7;
                }
              }
              
              @keyframes slideDown {
                from {
                  opacity: 0;
                  transform: translateX(-50%) translateY(-8px);
                }
                to {
                  opacity: 1;
                  transform: translateX(-50%) translateY(0);
                }
              }
            </style>
          `

          marker.setIcon(
            L.divIcon({
              html: isSelected ? selectedMarker : normalMarker,
              className: '',
              iconSize: isSelected ? [64, 64] : [48, 48],
              iconAnchor: isSelected ? [32, 32] : [24, 24],
            }),
          )
        })
        

      // Seçili istasyona zoom
      if (selectedStation) {
        map.setView([selectedStation.lat, selectedStation.lon], 8, {
          animate: true,
          duration: 1
        })
      }
    })
  }, [selectedStation])

  return <div ref={mapRef} style={{ height: '100%', width: '100%', borderRadius: '12px' }} />
}