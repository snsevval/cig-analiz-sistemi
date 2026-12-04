interface ElevationPoint {
  lat: number
  lon: number
  elevation: number
}

class ElevationApiService {
  private baseUrl = 'https://api.open-elevation.com/api/v1/lookup'

  async getElevationGrid(
    centerLat: number,
    centerLon: number,
    radiusKm: number = 3,
    gridSize: number = 15
  ): Promise<ElevationPoint[]> {
    const points: { latitude: number; longitude: number }[] = []
    
    // Grid oluştur
    const step = (radiusKm * 2) / gridSize / 111 // 111km ≈ 1 derece
    
    for (let i = 0; i < gridSize; i++) {
      for (let j = 0; j < gridSize; j++) {
        const lat = centerLat - radiusKm / 111 + (i * step)
        const lon = centerLon - radiusKm / 111 + (j * step)
        points.push({ latitude: lat, longitude: lon })
      }
    }

    // API'ye gönder (100'lük batch'ler halinde)
    const results: ElevationPoint[] = []
    
    for (let i = 0; i < points.length; i += 100) {
      const batch = points.slice(i, i + 100)
      
      const response = await fetch(this.baseUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ locations: batch })
      })
      
      const data = await response.json()
      
      data.results.forEach((result: any) => {
        results.push({
          lat: result.latitude,
          lon: result.longitude,
          elevation: result.elevation
        })
      })
    }
    
    return results
  }
}

export const elevationApi = new ElevationApiService()

export type { ElevationPoint }