interface WeatherData {
  time?: string[]
  timestamp?: string[]
  temperature_2m: number[]
  relative_humidity_2m: number[]
  precipitation: number[]
  snowfall: number[]
  wind_speed_10m: number[]
  wind_direction_10m: number[]
  shortwave_radiation: number[]
  surface_pressure: number[]
}

interface OpenMeteoRequest {
  latitude: number
  longitude: number
  startDate: string
  endDate: string
}

interface OpenMeteoResponse {
  latitude: number
  longitude: number
  elevation: number
  hourly: WeatherData
  hourly_units: {
    temperature_2m: string
    relative_humidity_2m: string
    precipitation: string
    snowfall: string
    wind_speed_10m: string
    wind_direction_10m: string
    shortwave_radiation: string
    surface_pressure: string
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
    julian: number    // ✅ EKLENDI
    TA: number
    RH: number
    VW: number
    DW: number
    ISWR: number
    OSWR: number      // ✅ EKLENDI (RSWR yerine)
    ILWR: number
    TSS: number
    TSG: number
    PSUM: number
    HS: number
    TS1: number
    TS2: number
    TS3: number
  }>
}

class OpenMeteoApiService {
  private baseUrl: string = 'https://archive-api.open-meteo.com/v1/archive'

  async getWeatherData(request: OpenMeteoRequest): Promise<OpenMeteoResponse> {
    const params = new URLSearchParams({
      latitude: request.latitude.toString(),
      longitude: request.longitude.toString(),
      start_date: request.startDate,
      end_date: request.endDate,
      hourly: [
        'temperature_2m',
        'relative_humidity_2m',
        'precipitation',
        'snowfall',
        'wind_speed_10m',
        'wind_direction_10m',
        'shortwave_radiation',
        'surface_pressure'
      ].join(','),
      wind_speed_unit: 'ms',
      timezone: 'Europe/Istanbul'
    })

    const url = `${this.baseUrl}?${params.toString()}`
    console.log('🔄 Fetching from Open-Meteo:', url)

    try {
      const response = await fetch(url)
      
      if (!response.ok) {
        const errorText = await response.text()
        console.error('❌ API Response Error:', response.status, errorText)
        throw new Error(`Open-Meteo API Error: ${response.statusText}`)
      }

      const data: OpenMeteoResponse = await response.json()
      
      console.log('📊 Raw API Response:', {
        latitude: data.latitude,
        longitude: data.longitude,
        elevation: data.elevation,
        hourlyKeys: Object.keys(data.hourly || {}),
        dataLength: data.hourly?.temperature_2m?.length || 0
      })

      if (!data.hourly || !data.hourly.temperature_2m || data.hourly.temperature_2m.length === 0) {
        throw new Error('No weather data returned from API')
      }
      
      console.log('✅ Open-Meteo data received:', data.hourly.temperature_2m.length, 'hours')
      
      return data
    } catch (error) {
      console.error('❌ Open-Meteo API error:', error)
      throw error
    }
  }

  /**
   * Julian Day hesapla (Unix epoch bazlı)
   */
  private calculateJulianDay(dateStr: string): number {
    const date = new Date(dateStr)
    const unixEpoch = 2440587.5  // 1970-01-01 00:00:00 UTC = Julian Day 2440587.5
    const msPerDay = 86400000
    return unixEpoch + (date.getTime() / msPerDay)
  }

  /**
   * Gelen uzun dalga radyasyonu hesapla (basitleştirilmiş)
   * Negatif sıcaklıklarda da çalışır
   */
  private calculateILWR(airTemp: number, relativeHumidity: number): number {
    // Sıcaklığı Kelvin'e çevir (negatif sıcaklıklarda da çalışır)
    const tempKelvin = airTemp + 273.15
    
    // Stefan-Boltzmann sabiti
    const sigma = 5.67e-8 // W/m²/K⁴
    
    // Atmosfer emisivitesi (Brutsaert 1975)
    // e = hava buharı basıncı (hPa)
    const saturationVaporPressure = 6.112 * Math.exp((17.67 * airTemp) / (airTemp + 243.5))
    const vaporPressure = (relativeHumidity / 100) * saturationVaporPressure
    
    // Atmosfer emisivitesi
    const emissivity = 1.24 * Math.pow(vaporPressure / tempKelvin, 1/7)
    
    // Gelen uzun dalga radyasyonu
    return emissivity * sigma * Math.pow(tempKelvin, 4)
  }

  convertToSmet(
    weatherData: OpenMeteoResponse,
    stationId: string,
    stationName: string
  ): SmetData {
    const hourly = weatherData.hourly
    
    if (!hourly || !hourly.temperature_2m) {
      throw new Error('Invalid weather data structure')
    }

    const timestamps = (hourly as any).time || hourly.timestamp
    
    if (!timestamps || !Array.isArray(timestamps)) {
      console.error('❌ Hourly data keys:', Object.keys(hourly))
      throw new Error('Time/timestamp data not found in API response')
    }

    const dataLength = timestamps.length
    console.log('📊 Converting', dataLength, 'records to SMET format')

    const smetData: SmetData = {
      header: {
        station_id: stationId,
        station_name: stationName,
        latitude: weatherData.latitude,
        longitude: weatherData.longitude,
        altitude: weatherData.elevation,
        timezone: 1
      },
      // ✅ MST96 formatı: timestamp julian TA RH VW DW ISWR OSWR ILWR TSS TSG PSUM HS ts1 ts2 ts3
      fields: ['timestamp', 'julian', 'TA', 'RH', 'VW', 'DW', 'ISWR', 'OSWR', 'ILWR', 'TSS', 'TSG', 'PSUM', 'HS', 'ts1', 'ts2', 'ts3'],
      data: []
    }

    let cumulativeSnow = 0

    for (let i = 0; i < dataLength; i++) {
      const temp = hourly.temperature_2m?.[i] ?? 0
      const rh = hourly.relative_humidity_2m?.[i] ?? 50
      const precip = hourly.precipitation?.[i] || 0
      const snowfallAmount = hourly.snowfall?.[i] || 0
      const iswr = hourly.shortwave_radiation?.[i] ?? 0
      
      // ✅ Ham veriyi kullan - units_offset ile Snowpack otomatik düzeltecek
      
      // 1. Kar yağışı hesaplama
      if (snowfallAmount > 0) {
        cumulativeSnow += snowfallAmount * 10  // cm cinsinden
      } else if (temp < 1 && precip > 0) {
        cumulativeSnow += precip * 10  // 1mm yağış ≈ 10cm kar
      }
      
      // 2. Kar erimesi (sıcaklık > 2°C)
      if (temp > 2 && cumulativeSnow > 0) {
        const meltRate = (temp - 2) * 0.5
        cumulativeSnow = Math.max(0, cumulativeSnow - meltRate)
      }
      
      cumulativeSnow = Math.max(0, cumulativeSnow)

      // Julian day hesapla
      const julianDay = this.calculateJulianDay(timestamps[i])

      // TSG: Ground Surface Temperature
      const tsg = temp - 2.0
      
      // TSS: Snow Surface Temperature
      const tss = cumulativeSnow > 0 ? Math.min(0, temp - 1) : tsg
      
      // OSWR: Outgoing (Reflected) Shortwave Radiation
      const albedo = cumulativeSnow > 5 ? 0.8 : 0.2
      const oswr = iswr * albedo
      
      // ILWR: Incoming Longwave Radiation
      const ilwr = this.calculateILWR(temp, rh)

      smetData.data.push({
        timestamp: timestamps[i],
        julian: julianDay,           // ✅ Julian day
        TA: temp,                    // Sıcaklık (°C)
        RH: rh / 100,                // ✅ 0-1 arası (93 → 0.93)
        VW: hourly.wind_speed_10m?.[i] ?? 0,
        DW: hourly.wind_direction_10m?.[i] ?? 0,
        ISWR: iswr,
        OSWR: oswr,                  // ✅ OSWR (RSWR yerine)
        ILWR: ilwr,
        TSS: tss,                    // ✅ Sıra: TSS önce
        TSG: tsg,                    // ✅ Sıra: TSG sonra
        PSUM: precip,
        HS: cumulativeSnow / 100,    // ✅ cm → m
        TS1: -999,
        TS2: -999,
        TS3: -999
      })
    }

    console.log('✅ SMET conversion complete:', smetData.data.length, 'records')
    console.log('❄️ Final snow depth:', cumulativeSnow.toFixed(1), 'cm')
    
    return smetData
  }

  generateSmetFile(smetData: SmetData): string {
    let smetContent = 'SMET 1.1 ASCII\n'
    smetContent += '[HEADER]\n'
    smetContent += `station_id       = ${smetData.header.station_id}\n`
    smetContent += `station_name     = ${smetData.header.station_name}\n`
    smetContent += `latitude         = ${smetData.header.latitude}\n`
    smetContent += `longitude        = ${smetData.header.longitude}\n`
    smetContent += `altitude         = ${smetData.header.altitude}\n`
    smetContent += `nodata           = -999\n`
    smetContent += `tz               = ${smetData.header.timezone}\n`
    smetContent += `creation         = ${new Date().toISOString()}\n`
    smetContent += `\n`
    smetContent += `fields           = ${smetData.fields.join(' ')}\n`
    smetContent += `units_offset     = 0 2440587.5 273.15 0 0 0 0 0 0 273.15 273.15 0 0 273.15 273.15 273.15\n`
    smetContent += `units_multiplier = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1\n`
    smetContent += `\n`
    smetContent += '[DATA]\n'

    smetData.data.forEach(row => {
      smetContent += `${row.timestamp}  ${row.julian.toFixed(5)}  ${row.TA.toFixed(1)}  ${(row.RH).toFixed(3)}  ${row.VW.toFixed(1)}  ${row.DW.toFixed(0)}  ${row.ISWR.toFixed(0)}  ${row.OSWR.toFixed(1)}  ${row.ILWR.toFixed(1)}  ${row.TSS.toFixed(1)}  ${row.TSG.toFixed(1)}  ${row.PSUM.toFixed(1)}  ${row.HS.toFixed(3)}  ${row.TS1.toFixed(1)}  ${row.TS2.toFixed(1)}  ${row.TS3.toFixed(1)}\n`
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

export const openMeteoApi = new OpenMeteoApiService()

export type {
  WeatherData,
  OpenMeteoRequest,
  OpenMeteoResponse,
  SmetData
}