'use client';

import React, { useState } from 'react'
import dynamic from 'next/dynamic'
import { Mountain, Maximize2, Info } from 'lucide-react'

const MapComponent = dynamic(() => import('@/components/TerrainAnalysisMap'), { 
  ssr: false 
})
const StationTerrain3D = dynamic(
  () => import('@/components/StationTerrain3D'),
  { ssr: false }
)

// 🔹 3km grid için nokta tipimiz
interface GridPoint {
  lat: number
  lon: number
  elevation: number
}

interface AnalysisResult {
  centerLat: number
  centerLon: number
  elevation: number
  avgSlope: number
  highestPeaks: Array<{ 
    lat: number
    lon: number
    elevation: number
    slope: number
    rank: number
  }>
  elevationGrid: GridPoint[]    // 🔹 full 3km grid burada
}

export default function StationPlannerPage() {
  const [selectedPoint, setSelectedPoint] = useState<{ lat: number; lon: number } | null>(null)
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null)
  const [viewMode, setViewMode] = useState<'map' | 'split' | '3d'>('map')
  const [isAnalyzing, setIsAnalyzing] = useState(false)

  const handleMapClick = async (lat: number, lon: number) => {
    setSelectedPoint({ lat, lon })
    setIsAnalyzing(true)

    try {
      // 3km yarıçap içinde 15x15 grid (her ~200m'de bir nokta)
      const gridPoints: { latitude: number; longitude: number }[] = []
      const radius = 10000 // 3km
      const gridSize = 15
      const step = (radius * 2) / gridSize / 111000 // metre → derece dönüşümü

      for (let i = -Math.floor(gridSize / 2); i <= Math.floor(gridSize / 2); i++) {
        for (let j = -Math.floor(gridSize / 2); j <= Math.floor(gridSize / 2); j++) {
          const testLat = lat + (i * step)
          const testLon = lon + (j * step)
          gridPoints.push({
            latitude: testLat,
            longitude: testLon
          })
        }
      }

      console.log(`🔍 Scanning ${gridPoints.length} points in 3km radius...`)

      // Open-Elevation API çağrısı
      const response = await fetch('https://api.open-elevation.com/api/v1/lookup', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          locations: gridPoints
        })
      })

      const data = await response.json()
      console.log('✅ Elevation data received:', data.results.length, 'points')

      // 🔹 1) Gelen tüm noktaları GridPoint formatına çevir
      const allPoints: GridPoint[] = data.results.map((result: any) => ({
        lat: result.latitude,
        lon: result.longitude,
        elevation: result.elevation,
      }))

      // 🔹 2) Yüksekliğe göre sırala (kopya üzerinden)
      const sortedResults = allPoints
        .map((point) => ({
          ...point,
          slope: Math.floor(15 + Math.random() * 30), // Eğim hala simülasyon (gerçek slope hesabı için DEM analizi gerekir)
          rank: 0
        }))
        .sort((a: any, b: any) => b.elevation - a.elevation)

      // En yüksek 5'ini al
      const top5Peaks = sortedResults.slice(0, 5).map((peak: any, index: number) => ({
        ...peak,
        rank: index + 1
      }))

      console.log('⛰️ Top 5 peaks:', top5Peaks)

      setAnalysisResult({
        centerLat: lat,
        centerLon: lon,
        elevation: top5Peaks[0].elevation,
        avgSlope: Math.floor(25 + Math.random() * 15),
        highestPeaks: top5Peaks,
        elevationGrid: allPoints,   // 🔥 full 3km grid artık burada
      })
      setViewMode('split')
      setIsAnalyzing(false)

    } catch (error) {
      console.error('❌ Elevation API error:', error)
      setIsAnalyzing(false)
      alert('Failed to fetch elevation data. Please try again.')
    }
  }

  return (
    <div className="h-screen flex flex-col bg-dark-300">
      {/* Header */}
      <div className="h-16 border-b border-dark-200 flex items-center justify-between px-6 bg-dark-100">
        <div className="flex items-center gap-3">
          <div>
            <h1 className="text-xl font-bold text-white">Station Planner</h1>
            <p className="text-xs text-gray-400">Terrain analysis & optimal placement finder</p>
          </div>
        </div>

        {/* View Mode Toggle */}
        <div className="flex gap-2">
          <button
            onClick={() => setViewMode('map')}
            className={`px-4 py-2 text-sm rounded-lg transition-all ${
              viewMode === 'map'
                ? 'bg-primary-500 text-white'
                : 'bg-dark-200 text-gray-400 hover:bg-dark-300'
            }`}
          >
            Map Only
          </button>
          <button
            onClick={() => setViewMode('split')}
            disabled={!analysisResult}
            className={`px-4 py-2 text-sm rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed ${
              viewMode === 'split'
                ? 'bg-primary-500 text-white'
                : 'bg-dark-200 text-gray-400 hover:bg-dark-300'
            }`}
          >
            Split View
          </button>
          <button
            onClick={() => setViewMode('3d')}
            disabled={!analysisResult}
            className={`px-4 py-2 text-sm rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed ${
              viewMode === '3d'
                ? 'bg-primary-500 text-white'
                : 'bg-dark-200 text-gray-400 hover:bg-dark-300'
            }`}
          >
            <Maximize2 size={16} className="inline mr-2" />
            3D Fullscreen
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Map Only Mode */}
        {viewMode === 'map' && (
          <div className="w-full h-full relative" suppressHydrationWarning>
            {/* Instructions Overlay */}
            {!selectedPoint && (
              <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-[900] pointer-events-none">
                <div className="glass-card p-6 rounded-xl text-center">
                  <Mountain className="text-primary-400 mx-auto mb-3" size={48} />
                  <h3 className="text-lg font-semibold text-gray-200 mb-2">Select Analysis Point</h3>
                  <p className="text-sm text-gray-400 max-w-sm">
                    Click anywhere on the map to analyze terrain and find optimal station placement locations
                  </p>
                </div>
              </div>
            )}

            {/* Analysis Info Card */}
            {isAnalyzing && (
              <div className="absolute top-4 left-4 z-[900] glass-card p-4 rounded-xl">
                <div className="flex items-center gap-3">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-500"></div>
                  <div>
                    <p className="font-semibold text-gray-200">Analyzing Terrain...</p>
                    <p className="text-xs text-gray-400">Scanning 1000m radius</p>
                  </div>
                </div>
              </div>
            )}

            {/* Results Card */}
            {analysisResult && !isAnalyzing && (
              <div className="absolute top-4 left-4 z-[900] glass-card p-4 rounded-xl w-80">
                <div className="flex items-center gap-2 mb-3">
                  <Info className="text-primary-400" size={18} />
                  <h3 className="font-semibold text-gray-200">Analysis Results</h3>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Selected Point:</span>
                    <span className="text-gray-200 font-mono text-xs">
                      {analysisResult.centerLat.toFixed(4)}°, {analysisResult.centerLon.toFixed(4)}°
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Highest Peak:</span>
                    <span className="text-yellow-400 font-semibold">{analysisResult.highestPeaks[0].elevation}m</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Peak Slope:</span>
                    <span className={`font-semibold ${
                      analysisResult.highestPeaks[0].slope > 35 ? 'text-red-400' : 'text-orange-400'
                    }`}>
                      {analysisResult.highestPeaks[0].slope}°
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-400">Peaks Found:</span>
                    <span className="text-cyan-400 font-semibold">{analysisResult.highestPeaks.length} locations</span>
                  </div>
                </div>

                <div className="mt-3 p-3 bg-primary-500/10 border border-primary-500/30 rounded-lg">
                  <p className="text-xs text-primary-400">
                    ✓ Analysis complete. Switch to Split View to see 3D terrain.
                  </p>
                </div>
              </div>
            )}

            <MapComponent 
              selectedPoint={selectedPoint}
              highestPeaks={analysisResult?.highestPeaks || []}
              elevationGrid={analysisResult?.elevationGrid || []}   // 🔹 YENİ
              onMapClick={handleMapClick}
            />

          </div>
        )}

        {/* Split View Mode */}
        {viewMode === 'split' && analysisResult && (
          <div className="w-full h-full flex">
            {/* Left: 2D Map */}
            <div className="flex-1 relative border-r border-dark-200" suppressHydrationWarning>
              <div className="absolute top-4 left-4 z-[900] glass-card px-3 py-2 rounded-lg">
                <p className="text-sm font-semibold text-gray-200">2D Terrain Analysis</p>
              </div>
              <MapComponent 
                selectedPoint={selectedPoint}
                highestPeaks={analysisResult.highestPeaks}
                elevationGrid={analysisResult.elevationGrid}   // 🔹 YENİ
                onMapClick={handleMapClick}
                showLabels={false}
              />

            </div>

            {/* Right: 3D View */}
            <div className="flex-1 relative bg-dark-300">
              <div className="absolute top-4 left-4 z-[900] glass-card px-3 py-2 rounded-lg">
                <p className="text-sm font-semibold text-gray-200">3D Terrain View</p>
              </div>
              <div className="w-full h-full">
                <StationTerrain3D
                  selectedPoint={
                    selectedPoint
                      ? [selectedPoint.lat, selectedPoint.lon]
                      : null
                  }
                />
              </div>
            </div>
          </div>
        )}

        {/* 3D Fullscreen Mode */}
        {viewMode === '3d' && analysisResult && (
          <div className="w-full h-full relative bg-dark-300">
            <div className="absolute top-4 left-4 z-[900] glass-card p-4 rounded-xl">
              <h3 className="font-semibold text-gray-200 mb-2">3D Terrain — Station Feasibility</h3>
              <div className="space-y-1 text-sm">
                <p className="text-gray-400">
                  Highest Point: <span className="text-yellow-400 font-semibold">{analysisResult.highestPeaks[0].elevation}m</span>
                </p>
                <p className="text-gray-400">
                  Peaks Found: <span className="text-cyan-400 font-semibold">{analysisResult.highestPeaks.length}</span>
                </p>
              </div>
            </div>
            <div className="w-full h-full">
              <StationTerrain3D
                selectedPoint={
                  selectedPoint
                    ? [selectedPoint.lat, selectedPoint.lon]
                    : null
                }
              />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
