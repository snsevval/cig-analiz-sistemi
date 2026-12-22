interface WeatherData {
  time?: string[]
  timestamp?: string[]
  T2M: number[]              // Temperature at 2m (°C)
  RH2M: number[]             // Relative Humidity at 2m (%)
  WS10M: number[]            // Wind Speed at 10m (m/s)
  WD10M: number[]            // Wind Direction at 10m (degrees)
  PRECTOTCORR: number[]      // Precipitation Corrected (mm/hour)
  ALLSKY_SFC_SW_DWN: number[] // ISWR - Incoming Shortwave Radiation (W/m²)
  ALLSKY_SFC_LW_DWN: number[] // ILWR - Incoming Longwave Radiation (W/m²)
  PS: number[]               // Surface Pressure (kPa)
}

interface NasaPowerRequest {
  latitude: number
  longitude: number
  startDate: string  // YYYYMMDD format
  endDate: string    // YYYYMMDD format
}

interface NasaPowerResponse {
  geometry: {
    type: string
    coordinates: [number, number, number] // [lon, lat, elevation]
  }
  properties: {
    parameter: Record<string, { [date: string]: number }>
  }
  header: {
    title: string
    api_version: string
    fill_value: string
  }
}

interface SmetData {
  header: {
    station_id: string
    station_name: string
    latitude: number
    longitude: number
    altitude: number
    timezone: number
  }
  fields: string[]
  data: Array<{
    timestamp: string
    julian: number
    TA: number      // Air Temperature (°C)
    RH: number      // Relative Humidity (0-1)
    VW: number      // Wind Speed (m/s)
    DW: number      // Wind Direction (degrees)
    ISWR: number    // Incoming Shortwave Radiation (W/m²)
    RSWR: number    // Reflected Shortwave (-999 = let Snowpack calculate)
    ILWR: number    // Incoming Longwave Radiation (W/m²)
    TSS: number     // Snow Surface Temperature (-999 = let Snowpack calculate)
    TSG: number     // Ground Surface Temperature (-999 = let Snowpack calculate)
    PSUM: number    // Precipitation (mm)
    HS: number      // Snow Height (m)
    TS1: number     // Soil temp 1 (-999)
    TS2: number     // Soil temp 2 (-999)
    TS3: number     // Soil temp 3 (-999)
  }>
}

class NasaPowerApiService {
  private baseUrl: string = 'https://power.larc.nasa.gov/api/temporal/hourly/point'

  /**
   * Format date to YYYYMMDD for NASA API
   */
  private formatDateForNasa(dateStr: string): string {
    const date = new Date(dateStr)
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const day = String(date.getDate()).padStart(2, '0')
    return `${year}${month}${day}`
  }

  /**
   * Format date from YYYYMMDDHH to ISO format
   */
  private formatNasaDateToISO(nasaDate: string): string {
    const year = nasaDate.substring(0, 4)
    const month = nasaDate.substring(4, 6)
    const day = nasaDate.substring(6, 8)
    const hour = nasaDate.substring(8, 10)
    return `${year}-${month}-${day}T${hour}:00:00`
  }

  /**
   * Calculate Julian Day from date string
   * Returns days since Unix epoch (1970-01-01)
   * SMET units_offset will add 2440587.5 for true Julian Day
   */
  private calculateJulianDay(dateStr: string): number {
    const date = new Date(dateStr)
    const unixEpoch = 2440587.5  // ✅ EKLE
    const msPerDay = 86400000
    return unixEpoch + (date.getTime() / msPerDay) 
  }

  /**
   * Gelen uzun dalga ışınımı (W/m²): açık gök emisivitesi Brutsaert (1975),
   * bulut düzeltmesi Crawford & Duchon (1999)
   */
  private estimateILWR(tempC: number, rh: number, cloudPercent: number): number {
    const tempK = tempC + 273.15
    const vaporPressure = (rh / 100) * 6.112 * Math.exp((17.67 * tempC) / (tempC + 243.5))
    const clearSky = Math.min(1, 1.24 * Math.pow(vaporPressure / tempK, 1 / 7))
    const cloud = cloudPercent / 100
    return (cloud + (1 - cloud) * clearSky) * 5.67e-8 * Math.pow(tempK, 4)
  }

  /**
   * NASA'nın günlük ortalama uzun dalga ışınımı (W/m²). Saatlik veri ~3 ay,
   * günlük veri ~5 gün gecikmeli yayımlanır. Anahtarlar: YYYYMMDD
   */
  private async getDailyILWR(latitude: number, longitude: number, start: string, end: string): Promise<Map<string, number>> {
    const params = new URLSearchParams({
      parameters: 'ALLSKY_SFC_LW_DWN',
      community: 'RE',
      latitude: latitude.toString(),
      longitude: longitude.toString(),
      start,
      end,
      format: 'JSON',
      'time-standard': 'LST' // yakın tarihli günlük veri UTC'de yayımlanmıyor
    })
    const response = await fetch(`https://power.larc.nasa.gov/api/temporal/daily/point?${params}`)
    if (!response.ok) throw new Error(`NASA günlük ışınım verisi alınamadı (${response.status})`)
    const daily: Record<string, number> = (await response.json()).properties.parameter.ALLSKY_SFC_LW_DWN
    return new Map(
      Object.entries(daily)
        .filter(([, value]) => value !== -999)
        .map(([day, value]) => [day, (value * 1000) / 24]) // kWh/m²/gün → W/m²
    )
  }

  /**
   * NASA verisini tamamlar:
   * - Yağış her zaman Open-Meteo'dan gelir (NASA dağlık bölgede az gösteriyor).
   * - Diğer değişkenler yalnızca NASA'nın boş bıraktığı saatlerde doldurulur
   *   (saatlik ışınım ~3 ay, sıcaklık/rüzgâr ~2 gün gecikmeli yayımlanıyor).
   * - Uzun dalga ışınımı NASA'nın günlük ortalamasıyla doldurulur; o da yoksa
   *   formülle hesaplanıp son 30 günün NASA ortalamasına göre ölçeklenir.
   *   SNOWPACK bu değişkene çok duyarlı, düzeltilmemiş formül riski düşük gösterir.
   */
  private async completeMissingData(
    request: NasaPowerRequest,
    parameter: Record<string, { [date: string]: number }>
  ): Promise<void> {
    const ilwrMissing = Object.values(parameter.ALLSKY_SFC_LW_DWN).includes(-999)

    // Ölçekleme için aralığın 30 gün öncesi de gerekir
    const firstDay = new Date(request.startDate)
    if (ilwrMissing) firstDay.setDate(firstDay.getDate() - 30)
    const start = this.formatDateForNasa(firstDay.toISOString())
    const end = this.formatDateForNasa(request.endDate)
    const isoDay = (day: string) => `${day.slice(0, 4)}-${day.slice(4, 6)}-${day.slice(6, 8)}`

    const params = new URLSearchParams({
      latitude: request.latitude.toString(),
      longitude: request.longitude.toString(),
      start_date: isoDay(start),
      end_date: isoDay(end),
      hourly: 'precipitation,temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,shortwave_radiation,cloud_cover',
      wind_speed_unit: 'ms',
      timezone: 'UTC'
    })
    const response = await fetch(`https://archive-api.open-meteo.com/v1/archive?${params}`)
    if (!response.ok) throw new Error(`Open-Meteo verisi alınamadı (${response.status})`)
    const { hourly } = await response.json()
    const keys: string[] = hourly.time.map((time: string) => time.replace(/[-T:]/g, '').slice(0, 10)) // YYYYMMDDHH

    const ilwr: Record<string, number> = {}
    if (ilwrMissing) {
      const daily = await this.getDailyILWR(request.latitude, request.longitude, start, end)
      const recentDays = new Set(Array.from(daily.keys()).sort().slice(-30))
      let nasaSum = 0, estimateSum = 0
      keys.forEach((key, i) => {
        if (hourly.temperature_2m[i] === null) return
        ilwr[key] = this.estimateILWR(hourly.temperature_2m[i], hourly.relative_humidity_2m[i], hourly.cloud_cover[i])
        const day = key.slice(0, 8)
        if (recentDays.has(day)) {
          nasaSum += daily.get(day)!
          estimateSum += ilwr[key]
        }
      })
      if (estimateSum === 0) throw new Error('NASA günlük ışınım verisi bulunamadı')
      const scale = nasaSum / estimateSum
      for (const key of Object.keys(ilwr)) {
        ilwr[key] = daily.get(key.slice(0, 8)) ?? ilwr[key] * scale
      }
    }

    parameter.PRECTOTCORR = {}
    keys.forEach((key, i) => {
      parameter.PRECTOTCORR[key] = hourly.precipitation[i] ?? 0

      const substitutes: Record<string, number | null | undefined> = {
        T2M: hourly.temperature_2m[i],
        RH2M: hourly.relative_humidity_2m[i],
        WS10M: hourly.wind_speed_10m[i],
        WD10M: hourly.wind_direction_10m[i],
        ALLSKY_SFC_SW_DWN: hourly.shortwave_radiation[i],
        ALLSKY_SFC_LW_DWN: ilwr[key]
      }
      for (const [name, value] of Object.entries(substitutes)) {
        if (parameter[name][key] === -999 && value != null) parameter[name][key] = value
      }
    })
  }

  async getWeatherData(request: NasaPowerRequest): Promise<NasaPowerResponse> {
    const startDate = this.formatDateForNasa(request.startDate)
    const endDate = this.formatDateForNasa(request.endDate)

    // NASA POWER parameters
    const parameters = [
      'T2M',                 // Temperature at 2m
      'RH2M',                // Relative Humidity at 2m
      'WS10M',               // Wind Speed at 10m
      'WD10M',               // Wind Direction at 10m
      'PRECTOTCORR',         // Precipitation Corrected
      'ALLSKY_SFC_SW_DWN',   // ISWR - Incoming Shortwave Radiation
      'ALLSKY_SFC_LW_DWN',   // ILWR - Incoming Longwave Radiation
      'PS'                   // Surface Pressure
    ].join(',')

    const params = new URLSearchParams({
      parameters: parameters,
      community: 'RE',  // Renewable Energy community
      longitude: request.longitude.toString(),
      latitude: request.latitude.toString(),
      start: startDate,
      end: endDate,
      format: 'JSON',
      'time-standard': 'UTC'  // ✅ Use UTC for consistency
    })

    const url = `${this.baseUrl}?${params.toString()}`
    console.log('🔄 Fetching from NASA POWER:', url)

    try {
      const response = await fetch(url)
      
      if (!response.ok) {
        const errorText = await response.text()
        console.error('❌ NASA API Response Error:', response.status, errorText)
        throw new Error(`NASA POWER API Error: ${response.statusText}`)
      }

      const data: NasaPowerResponse = await response.json()
      
      console.log('📊 NASA POWER Response:', {
        latitude: data.geometry.coordinates[1],
        longitude: data.geometry.coordinates[0],
        elevation: data.geometry.coordinates[2],
        parameters: Object.keys(data.properties.parameter),
        dataPoints: Object.keys(data.properties.parameter.T2M || {}).length
      })

      if (!data.properties || !data.properties.parameter) {
        throw new Error('No weather data returned from NASA POWER API')
      }
      
      const parameterKeys = Object.keys(data.properties.parameter)
      const dataLength = Object.keys(data.properties.parameter[parameterKeys[0]] || {}).length
      
      console.log('✅ NASA POWER data received:', dataLength, 'hourly records')

      await this.completeMissingData(request, data.properties.parameter)
      
      return data
    } catch (error) {
      console.error('❌ NASA POWER API error:', error)
      throw error
    }
  }

  convertToSmet(
    weatherData: NasaPowerResponse,
    stationId: string,
    stationName: string
  ): SmetData {
    const params = weatherData.properties.parameter
    
    if (!params || !params.T2M) {
      throw new Error('Invalid weather data structure from NASA POWER')
    }

    // Get timestamps from any parameter (they're all the same)
    const timestamps = Object.keys(params.T2M).sort()
    
    if (!timestamps || timestamps.length === 0) {
      throw new Error('No timestamp data found in NASA POWER response')
    }

    const dataLength = timestamps.length
    console.log('📊 Converting', dataLength, 'records to SMET format')

    const smetData: SmetData = {
      header: {
        station_id: stationId,
        station_name: stationName,
        latitude: weatherData.geometry.coordinates[1],
        longitude: weatherData.geometry.coordinates[0],
        altitude: weatherData.geometry.coordinates[2],
        timezone: 1  // Turkey timezone (UTC+3)
      },
      // SMET format: timestamp julian TA RH VW DW ISWR RSWR ILWR TSS TSG PSUM HS ts1 ts2 ts3
      fields: ['timestamp', 'TA', 'RH', 'VW', 'DW', 'ISWR', 'RSWR', 'ILWR', 'TSS', 'TSG', 'PSUM', 'HS', 'ts1', 'ts2', 'ts3'],
      data: []
    }

    for (let i = 0; i < timestamps.length; i++) {
      const nasaTimestamp = timestamps[i]
      const isoTimestamp = this.formatNasaDateToISO(nasaTimestamp)
      
      // Get values from NASA POWER
      const temp = params.T2M[nasaTimestamp] ?? 0
      const rh = params.RH2M[nasaTimestamp] ?? 50
      const windSpeed = params.WS10M[nasaTimestamp] ?? 0
      const windDir = params.WD10M[nasaTimestamp] ?? 0
      const precip = params.PRECTOTCORR[nasaTimestamp] || 0  // mm/hour
      const iswr = params.ALLSKY_SFC_SW_DWN[nasaTimestamp] ?? 0  // W/m²
      const ilwr = params.ALLSKY_SFC_LW_DWN[nasaTimestamp] ?? 0  // W/m²
      const pressure = params.PS[nasaTimestamp] ?? 101.325  // kPa

      // Calculate Julian day
      const julianDay = this.calculateJulianDay(isoTimestamp)

      // Ground and snow surface temperatures (TSG + TSS)
      const groundTemp = temp - 2.0                // TSG ~ ground temp
      const snowSurfaceTemp = Math.min(0, temp - 1.0) // TSS ~ snow surface temp

      smetData.data.push({
        timestamp: isoTimestamp,
        julian: julianDay,
        TA: temp,                    // Temperature (°C)
        RH: rh / 100,                // Relative Humidity (0-1)
        VW: windSpeed,               // Wind Speed (m/s)
        DW: windDir,                 // Wind Direction (degrees)
        ISWR: iswr,                  // ✅ Real NASA data (W/m²)
        RSWR: -999,                  // ❌ Let Snowpack calculate from albedo
        ILWR: ilwr,                  // ✅ Real NASA data (W/m²)
        TSS: snowSurfaceTemp,        // ✅ Artık gerçek değer
        TSG: groundTemp,             // aynısı tsg den
        PSUM: precip,                // Precipitation (mm)
        HS: -999,                    // ❌ Let Snowpack calculate from PSUM + SNO
        TS1: -999,                   // Soil temperature 1
        TS2: -999,                   // Soil temperature 2
        TS3: -999                    // Soil temperature 3
      })
    }

    console.log('✅ SMET conversion complete:', smetData.data.length, 'records')
    console.log('🌞 ISWR range:', 
      Math.min(...smetData.data.map(d => d.ISWR)).toFixed(1), '-',
      Math.max(...smetData.data.map(d => d.ISWR)).toFixed(1), 'W/m²'
    )
    console.log('🌙 ILWR range:', 
      Math.min(...smetData.data.map(d => d.ILWR)).toFixed(1), '-',
      Math.max(...smetData.data.map(d => d.ILWR)).toFixed(1), 'W/m²'
    )
    console.log('🌡️ Temperature range:',
      Math.min(...smetData.data.map(d => d.TA)).toFixed(1), '-',
      Math.max(...smetData.data.map(d => d.TA)).toFixed(1), '°C'
    )
    console.log('💧 Total precipitation:',
      smetData.data.reduce((sum, d) => sum + d.PSUM, 0).toFixed(1), 'mm'
    )
    console.log('ℹ️ HS set to -999 (Snowpack will calculate from PSUM + SNO)')
    
    return smetData
  }

  generateSmetFile(smetData: SmetData): string {
    let smetContent = 'SMET 1.1 ASCII\n'
    smetContent += '[HEADER]\n'
    smetContent += `station_id       = ${smetData.header.station_id}\n`
    // SMET'te '#' yorum başlatır; 'Bölge #3' adı kesilmesin
    smetContent += `station_name     = ${String(smetData.header.station_name).replace(/#\s*/g, '')}\n`
    smetContent += `latitude         = ${smetData.header.latitude}\n`
    smetContent += `longitude        = ${smetData.header.longitude}\n`
    smetContent += `altitude         = ${smetData.header.altitude}\n`
    smetContent += `nodata           = -999\n`
    smetContent += `tz               = ${smetData.header.timezone}\n`
    smetContent += `creation         = ${new Date().toISOString()}\n`
    smetContent += `source           = NASA POWER API, Open-Meteo (PSUM + gap filling)\n`
    smetContent += `fields           = ${smetData.fields.join(' ')}\n`
    smetContent += `units_offset     = 0 273.15 0 0 0 0 0 0 273.15 273.15 0 0 273.15 273.15 273.15\n`
    smetContent += `units_multiplier = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\n`
    smetContent += '[DATA]\n'

    smetData.data.forEach(row => {
      smetContent += `${row.timestamp}  ${row.TA.toFixed(1)}  ${row.RH.toFixed(3)}  ${row.VW.toFixed(1)}  ${row.DW.toFixed(0)}  ${row.ISWR.toFixed(1)}  ${row.RSWR.toFixed(1)}  ${row.ILWR.toFixed(1)}  ${row.TSS.toFixed(1)}  ${row.TSG.toFixed(1)}  ${row.PSUM.toFixed(1)}  ${row.HS.toFixed(3)}  ${row.TS1.toFixed(1)}  ${row.TS2.toFixed(1)}  ${row.TS3.toFixed(1)}\n`
    })

    return smetContent
  }

  async downloadSmetFile(smetContent: string, filename: string) {
    const blob = new Blob([smetContent], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }
}

export const nasaPowerApi = new NasaPowerApiService()

export type {
  WeatherData,
  NasaPowerRequest,
  NasaPowerResponse,
  SmetData
}