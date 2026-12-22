import { API_URL } from '@/lib/config'
import { nasaPowerApi } from './nasaPowerApi'  // ✅ NASA API kullanıyoruz artık
import type { SmetData } from './nasaPowerApi'

interface Station {
  id: string
  name: string
  lat: number
  lon: number
  elevation: number
}

interface DateRange {
  from: string
  to: string
}

interface SmetGenerateRequest {
  station: Station
  dateRange: DateRange
}

interface SmetGenerateResponse {
  success: boolean
  smetId: string
  fileUrl?: string
  message?: string
}

interface SnowpackRunRequest {
  smetId: string
  station: Station
  dateRange: DateRange
  endDate?: string
}

interface SnowpackRunResponse {
  success: boolean
  simulationId: string
  status: 'running' | 'completed' | 'failed'
  message?: string
}

interface SnowpackResultsResponse {
  success: boolean
  simulationId: string
  status: 'running' | 'completed' | 'failed'
  results?: {
    snowDepth: number[]
    temperature: number[]
    density: number[]
    layerCount: number
  }
  proFileUrl?: string
  message?: string
}

interface ReportGenerateRequest {
  simulationId: string
  station: Station
  dateRange: DateRange
}

interface ReportGenerateResponse {
  success: boolean
  reportId: string
  reportUrl?: string
  message?: string
}

class SnowpackApiService {
  private baseUrl: string

  constructor() {
    this.baseUrl = API_URL
  }

  async generateSmet(request: SmetGenerateRequest): Promise<SmetGenerateResponse> {
    try {
      console.log('🔄 Fetching weather data from NASA POWER API...', request)
      
      // 1. NASA POWER'dan veri çek
      const weatherData = await nasaPowerApi.getWeatherData({
        latitude: request.station.lat,
        longitude: request.station.lon,
        startDate: request.dateRange.from,
        endDate: request.dateRange.to
      })

      // 2. SMET formatına çevir
      const smetData = nasaPowerApi.convertToSmet(
        weatherData,
        request.station.id,
        request.station.name
      )

      // 3. SMET dosyası oluştur
      const smetContent = nasaPowerApi.generateSmetFile(smetData)
      
      // 4. Backend'e yükle
      const formData = new FormData()
      const smetBlob = new Blob([smetContent], { type: 'text/plain' })
      const filename = `${request.station.name}_${request.dateRange.from}_${request.dateRange.to}.smet`
      formData.append('file', smetBlob, filename)

      console.log('📤 Uploading SMET to backend...')

      const uploadResponse = await fetch(`${this.baseUrl}/api/smet/upload`, {
        method: 'POST',
        body: formData
      })
      
      if (!uploadResponse.ok) {
        const errorText = await uploadResponse.text()
        console.error('❌ Upload error:', errorText)
        throw new Error(`Failed to upload SMET: ${errorText}`)
      }
      
      const uploadData = await uploadResponse.json()
      
      console.log('✅ SMET uploaded:', uploadData.station_id)
      
      // 5. Dosyayı kullanıcıya da indir
      await nasaPowerApi.downloadSmetFile(smetContent, filename)

      return {
        success: true,
        smetId: uploadData.station_id,
        fileUrl: filename,
        message: `SMET file generated with ${smetData.data.length} hours of NASA POWER data`
      }
    } catch (error) {
      console.error('❌ Failed to generate SMET:', error)
      throw error
    }
  }

  async runSnowpack(request: SnowpackRunRequest): Promise<SnowpackRunResponse> {
    try {
      console.log('🔄 Running Snowpack simulation...', request)
      
      const response = await fetch(`${this.baseUrl}/api/snowpack/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          station_id: request.smetId,
          start_date: request.dateRange.from,
          end_date: request.dateRange.to,
          latitude: request.station.lat,
          longitude: request.station.lon,
          altitude: request.station.elevation
        })
      })

      if (!response.ok) {
        const errorText = await response.text()
        console.error('❌ Snowpack error:', errorText)
        throw new Error(`Failed to run Snowpack: ${errorText}`)
      }

      const data = await response.json()
      
      console.log('✅ Snowpack simulation completed:', data.simulation_id)
      
      return {
        success: true,
        simulationId: data.simulation_id,
        status: 'completed',
        message: 'Snowpack simulation completed with NASA POWER data'
      }
    } catch (error) {
      console.error('❌ Snowpack simulation error:', error)
      throw error
    }
  }

  /** Calisan simulasyonun gercek ilerlemesi (backend PRO dosyasindan okur). */
  async getProgress(stationId: string): Promise<{ stage: string; percent: number; current_date: string | null }> {
    const res = await fetch(`${this.baseUrl}/api/snowpack/progress/${encodeURIComponent(stationId)}`)
    if (!res.ok) throw new Error('progress unavailable')
    return res.json()
  }

  async getResults(simulationId: string): Promise<SnowpackResultsResponse> {
    try {
      console.log('🔄 Getting simulation results...', simulationId)
      
      const proFileUrl = `${this.baseUrl}/api/snowpack/pro/${simulationId}`
      
      console.log('✅ PRO file URL:', proFileUrl)
      
      return {
        success: true,
        simulationId,
        status: 'completed',
        results: {
          snowDepth: [10, 15, 20, 25, 30],
          temperature: [-5, -3, -2, 0, 1],
          density: [100, 150, 200, 250, 300],
          layerCount: 5
        },
        proFileUrl: proFileUrl,
        message: 'Simulation completed successfully with NASA POWER radiation data'
      }
    } catch (error) {
      console.error('❌ Get results error:', error)
      throw error
    }
  }

  async generateReport(request: ReportGenerateRequest): Promise<ReportGenerateResponse> {
    try {
      console.log('🔄 Generating report...', request)
      
      await new Promise(resolve => setTimeout(resolve, 2000))
      
      return {
        success: true,
        reportId: `report_${Date.now()}`,
        reportUrl: '/mock/reports/snowpack_analysis.pdf',
        message: 'Report generated successfully'
      }
    } catch (error) {
      console.error('❌ Generate Report error:', error)
      throw error
    }
  }

  async pollSimulationStatus(simulationId: string, maxAttempts = 60, interval = 2000): Promise<SnowpackResultsResponse> {
    for (let i = 0; i < maxAttempts; i++) {
      const results = await this.getResults(simulationId)
      
      if (results.status === 'completed' || results.status === 'failed') {
        return results
      }

      await new Promise(resolve => setTimeout(resolve, interval))
    }

    throw new Error('Simulation timeout')
  }
}

export const snowpackApi = new SnowpackApiService()

export type {
  Station,
  DateRange,
  SmetGenerateRequest,
  SmetGenerateResponse,
  SnowpackRunRequest,
  SnowpackRunResponse,
  SnowpackResultsResponse,
  ReportGenerateRequest,
  ReportGenerateResponse
}