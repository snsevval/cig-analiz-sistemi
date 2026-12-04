// API Client - Backend'den veri çeker
import { API_URL } from '@/lib/config'

const API_BASE = API_URL

export interface Metrics {
  avg_temp: number
  avg_humidity: number
  avg_wind: number
  max_temp: number
  min_temp: number
  total_records: number
  valid_records: number
  data_quality: number
}

export interface TimeSeriesData {
  timestamp: string
  value: number
}

export interface TableRow {
  ts_local: string
  temperature: number | null
  rel_humidity: number | null
  abs_air_pressure: number | null
  wind_speed: number | null
  wind_direction: number | null
  precip_intensity: number | null
  snow_depth_cm: number | null
  precip_type: string | null
  // 🆕 Depth Sensor Kolonları (21 adet)
  '0_metre': number | null
  '0_25_metre': number | null
  '0.5_metre': number | null
  '0_75_metre': number | null
  '1_metre': number | null
  '1_25_metre': number | null
  '1_5_metre': number | null
  '1.75_metre': number | null
  '2_metre': number | null
  '2_25_metre': number | null
  '2_5_metre': number | null
  '2_75_metre': number | null
  '3_metre': number | null
  '3_25_metre': number | null
  '3_5_metre': number | null
  '3_75_metre': number | null
  '4_metre': number | null
  '4_25_metre': number | null
  '4_5metre': number | null
  '4_75metre': number | null
  '5metre': number | null
}

export interface TableResponse {
  data: TableRow[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

// Health Check
export const checkHealth = async () => {
  const res = await fetch(`${API_BASE}/api/health`)
  if (!res.ok) throw new Error('Health check failed')
  return res.json()
}

// Metrikler
export const fetchMetrics = async (startDate: string, endDate: string): Promise<Metrics> => {
  const params = new URLSearchParams({ start_date: startDate, end_date: endDate })
  const res = await fetch(`${API_BASE}/api/metrics?${params}`)
  if (!res.ok) throw new Error('Failed to fetch metrics')
  return res.json()
}

// Son sensör kaydının zamanı ("YYYY-MM-DD HH:MM:SS"), kayıt yoksa null
export const fetchLatestTimestamp = async (): Promise<string | null> => {
  const res = await fetch(`${API_BASE}/api/latest`)
  if (!res.ok) throw new Error('Failed to fetch latest record')
  return (await res.json()).ts_local ?? null
}

// Zaman Serisi
export const fetchTimeSeries = async (
  column: string,
  startDate?: string,
  endDate?: string,
  limit: number = 1000,
  hourly: boolean = false
): Promise<TimeSeriesData[]> => {
  let url = `${API_BASE}/api/timeseries/${column}?limit=${limit}&hourly=${hourly}`
  if (startDate) url += `&start_date=${startDate}`
  if (endDate) url += `&end_date=${endDate}`
  
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Failed to fetch ${column} data`)
  return res.json()
}

// Tablo Verisi
export const fetchTableData = async (
  startDate?: string,
  endDate?: string,
  page: number = 1,
  pageSize: number = 50
): Promise<TableResponse> => {
  let url = `${API_BASE}/api/table-data?page=${page}&page_size=${pageSize}`
  if (startDate) url += `&start_date=${startDate}`
  if (endDate) url += `&end_date=${endDate}`
  
  const res = await fetch(url)
  if (!res.ok) throw new Error('Failed to fetch table data')
  return res.json()
}

// 🆕 Depth Sensor Yardımcı Fonksiyonlar

/**
 * Depth sensor kolon isimlerini metreye çevirir
 * '0_metre' -> 0, '4_5metre' -> 4.5
 */
export const parseDepthColumn = (colName: string): number => {
  // '5metre' -> 5
  if (colName.match(/^\d+metre$/)) {
    return parseFloat(colName.replace('metre', ''))
  }
  // '4_5metre' -> 4.5
  if (colName.match(/^\d+_\d+metre$/)) {
    return parseFloat(colName.replace('_', '.').replace('metre', ''))
  }
  // '0.5_metre' -> 0.5
  if (colName.match(/^\d+\.\d+_metre$/)) {
    return parseFloat(colName.replace('_metre', ''))
  }
  // '0_25_metre' -> 0.25
  const parts = colName.replace('_metre', '').split('_')
  if (parts.length === 2) {
    return parseFloat(`${parts[0]}.${parts[1]}`)
  }
  return 0
}

/**
 * Depth sensor kolonlarını sıralı liste olarak döner
 */
export const getDepthColumns = (): string[] => {
  return [
    '0_metre',
    '0_25_metre',
    '0.5_metre',
    '0_75_metre',
    '1_metre',
    '1_25_metre',
    '1_5_metre',
    '1.75_metre',
    '2_metre',
    '2_25_metre',
    '2_5_metre',
    '2_75_metre',
    '3_metre',
    '3_25_metre',
    '3_5_metre',
    '3_75_metre',
    '4_metre',
    '4_25_metre',
    '4_5metre',
    '4_75metre',
    '5metre',
  ]
}

/**
 * TableRow'dan depth sensor verilerini çıkarır ve grafik için hazırlar
 */
export const extractDepthData = (row: TableRow) => {
  const depths = getDepthColumns()
  return depths.map(col => ({
    depth: parseDepthColumn(col),
    value: row[col as keyof TableRow] as number | null,
    label: `${parseDepthColumn(col)}m`
  })).filter(d => d.value !== null)
}