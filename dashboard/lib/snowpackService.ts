// dashboard/lib/snowpackService.ts
import { API_URL } from '@/lib/config'

interface SnowpackDates {
  spinupStart: string
  spinupEnd: string
  durationMonths: number
}

interface SpinupResult {
  simulation_id: string
  spinup_start: string
  spinup_end: string
  duration_months: number
  final_snow_depth: number
  sno_file: string
}

interface ActualResult {
  simulation_id: string
  status: string
  initial_snow_depth: number
  pro_file: string
}

interface ScreenshotResult {
  success: boolean
  simulation_id: string
  screenshot_url: string
}

class SnowpackService {
  private baseUrl = API_URL
  
  /**
   * Spin-up tarihini hesapla (1 Ağustos'tan başla, max 6 ay)
   */
  calculateSpinupDates(userStartDate: string): SnowpackDates {
    const userDate = new Date(userStartDate)
    const userYear = userDate.getFullYear()
    const userMonth = userDate.getMonth() + 1 // 1-12
    
    // Ocak-Temmuz: Önceki yılın Ağustos 1
    // Ağustos-Aralık: Bu yılın Ağustos 1
    let spinupYear = userMonth < 8 ? userYear - 1 : userYear
    const spinupStart = `${spinupYear}-08-01`
    
    // Süreyi hesapla
    const spinupDate = new Date(spinupStart)
    const diffMs = userDate.getTime() - spinupDate.getTime()
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24))
    let spinupMonths = Math.round((diffDays / 30) * 10) / 10
    
    // Max 6 ay spin-up
    const MAX_SPINUP_DAYS = 180
    let finalSpinupStart = spinupStart
    
    if (diffDays > MAX_SPINUP_DAYS) {
      const maxSpinupDate = new Date(userDate)
      maxSpinupDate.setDate(maxSpinupDate.getDate() - MAX_SPINUP_DAYS)
      finalSpinupStart = maxSpinupDate.toISOString().split('T')[0]
      spinupMonths = 6.0
      console.log(`⚠️ Spin-up limited to 6 months: ${finalSpinupStart}`)
    }
    
    return {
      spinupStart: finalSpinupStart,
      spinupEnd: userStartDate,
      durationMonths: spinupMonths
    }
  }
  
  /**
   * PHASE 1: Spin-up simülasyonu çalıştır
   */
  async runSpinup(
    stationId: string,
    userStartDate: string,
    latitude: number,
    longitude: number,
    altitude: number
  ): Promise<SpinupResult> {
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    console.log('🔄 PHASE 1: SPIN-UP STARTING')
    
    const dates = this.calculateSpinupDates(userStartDate)
    console.log(`📅 Spin-up: ${dates.spinupStart} → ${dates.spinupEnd}`)
    console.log(`⏱️  Duration: ${dates.durationMonths} months`)
    
    const response = await fetch(`${this.baseUrl}/api/snowpack/spinup`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        station_id: stationId,
        user_start_date: userStartDate,
        latitude,
        longitude,
        altitude
      })
    })
    
    if (!response.ok) {
      const error = await response.text()
      throw new Error(`Spin-up failed: ${error}`)
    }
    
    const result: SpinupResult = await response.json()
    console.log('✅ SPIN-UP COMPLETED')
    console.log(`❄️  Final snow depth: ${result.final_snow_depth}m`)
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    
    return result
  }
  
  /**
   * PHASE 2: Actual simülasyon çalıştır
   */
  async runActual(
    stationId: string,
    startDate: string,
    endDate: string,
    latitude: number,
    longitude: number,
    altitude: number
  ): Promise<ActualResult> {
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    console.log('🔄 PHASE 2: ACTUAL SIMULATION STARTING')
    console.log(`📅 Period: ${startDate} → ${endDate}`)
    
    const response = await fetch(`${this.baseUrl}/api/snowpack/actual`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        station_id: stationId,
        start_date: startDate,
        end_date: endDate,
        use_spinup: true,
        latitude,
        longitude,
        altitude
      })
    })
    
    if (!response.ok) {
      const error = await response.text()
      throw new Error(`Actual simulation failed: ${error}`)
    }
    
    const result: ActualResult = await response.json()
    console.log('✅ ACTUAL SIMULATION COMPLETED')
    console.log(`📊 Simulation ID: ${result.simulation_id}`)
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    
    return result
  }
  
  /**
   * PHASE 3: NIViz screenshot oluştur
   */
  async generateScreenshot(simulationId: string): Promise<ScreenshotResult> {
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    console.log('🔄 PHASE 3: GENERATING SCREENSHOT')
    console.log(`🎨 Simulation ID: ${simulationId}`)
    
    const response = await fetch(`${this.baseUrl}/api/snowpack/screenshot`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ simulation_id: simulationId })
    })
    
    if (!response.ok) {
      const error = await response.text()
      throw new Error(`Screenshot failed: ${error}`)
    }
    
    const result: ScreenshotResult = await response.json()
    console.log('✅ SCREENSHOT COMPLETED')
    console.log(`📸 URL: ${result.screenshot_url}`)
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    
    return result
  }
  
  /**
   * TAM WORKFLOW: Spin-up + Actual + Screenshot
   */
  async runFullAnalysis(
    stationId: string,
    startDate: string,
    endDate: string,
    latitude: number,
    longitude: number,
    altitude: number,
    onProgress?: (phase: string, message: string) => void
  ) {
    console.log('🚀 FULL SNOWPACK ANALYSIS STARTING')
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
    
    try {
      // PHASE 1: SPIN-UP
      onProgress?.('spinup', 'Running spin-up simulation from August 1st...')
      const spinupResult = await this.runSpinup(
        stationId,
        startDate,
        latitude,
        longitude,
        altitude
      )
      
      // PHASE 2: ACTUAL
      onProgress?.('actual', 'Running actual simulation with spin-up profile...')
      const actualResult = await this.runActual(
        stationId,
        startDate,
        endDate,
        latitude,
        longitude,
        altitude
      )
      
      // PHASE 3: SCREENSHOT
      onProgress?.('screenshot', 'Generating NIViz visualization...')
      const screenshotResult = await this.generateScreenshot(
        actualResult.simulation_id
      )
      
      console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
      console.log('✅✅✅ FULL ANALYSIS COMPLETED! ✅✅✅')
      console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')
      
      return {
        spinup: spinupResult,
        actual: actualResult,
        screenshot: screenshotResult
      }
      
    } catch (error) {
      console.error('❌ ANALYSIS FAILED:', error)
      throw error
    }
  }
}

export const snowpackService = new SnowpackService()
export type { SnowpackDates, SpinupResult, ActualResult, ScreenshotResult }