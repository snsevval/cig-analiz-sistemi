'use client'

import React, { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Search, Download, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react'
import { fetchTableData } from '@/lib/api'
import type { TableRow } from '@/lib/api'

interface DataTableProps {
  refreshTrigger?: Date
  useExternalAPI?: boolean
  // Sensör verisinin aralığı ("YYYY-MM-DD HH:MM:SS")
  from?: string
  to?: string
}

export default function DataTable({ refreshTrigger, useExternalAPI = false, from, to }: DataTableProps) {
  const [data, setData] = useState<TableRow[]>([])
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(50)
  const [totalPages, setTotalPages] = useState(0)
  const [totalRecords, setTotalRecords] = useState(0)
  const [searchTerm, setSearchTerm] = useState('')
  const [lastUpdate, setLastUpdate] = useState<Date>(new Date())
  const [showDepthSensors, setShowDepthSensors] = useState(false)
  const topScrollRef = React.useRef<HTMLDivElement>(null)
  const bottomScrollRef = React.useRef<HTMLDivElement>(null)

  const loadData = async () => {
    try {
      setLoading(true)

      if (useExternalAPI) {
        // Open-Meteo verisini session storage'dan al
        const externalData = sessionStorage.getItem('externalAPIData')
        
        if (externalData) {
          const parsed = JSON.parse(externalData)
          const hourlyData = parsed.data.hourly

          // Open-Meteo verisini TableRow formatına dönüştür
          const convertedData: TableRow[] = hourlyData.time.map((time: string, index: number) => ({
            ts_local: time,
            temperature: hourlyData.temperature_2m[index],
            rel_humidity: hourlyData.relative_humidity_2m[index],
            abs_air_pressure: hourlyData.surface_pressure ? hourlyData.surface_pressure[index] : null,
            wind_speed: hourlyData.wind_speed_10m[index],
            wind_direction: hourlyData.wind_direction_10m[index],
            precip_intensity: hourlyData.precipitation[index],
            snow_depth_cm: hourlyData.snow_depth ? hourlyData.snow_depth[index] : 0.0,
            snow_status: hourlyData.snow_depth && hourlyData.snow_depth[index] > 0 ? 'Snow' : 'No Snow',
            snow_depth_mm: hourlyData.snow_depth ? hourlyData.snow_depth[index] * 10 : 0,
            precip_type_code: null,
            precip_type: null,
            radiation: null,
            shm_block_temp: null,
            shm_ambient_temp: null,
            voltage: null,
            current: null,
            power: null,
            signal_status: null,
            datafile_status: null,
            ts_utc: time,
            date_folder: null,
            file_name: null,
            file_url: null,
            line_index: null,
            // Depth sensor'lar Open-Meteo'da yok
            depth_5_00m: null,
            depth_4_75m: null,
            depth_4_50m: null,
            depth_4_25m: null,
            depth_4_00m: null,
            depth_3_75m: null,
            depth_3_50m: null,
            depth_3_25m: null,
            depth_3_00m: null,
            depth_2_75m: null,
            depth_2_50m: null,
            depth_2_25m: null,
            depth_2_00m: null,
            depth_1_75m: null,
            depth_1_50m: null,
            depth_1_25m: null,
            depth_1_00m: null,
            depth_0_75m: null,
            depth_0_50m: null,
            depth_0_25m: null,
            depth_0_00m: null,
            soil_0_00m: null,
            soil_0_25cm: null,
          }))

          // Ters sırala (en yeni üstte) ve pagination
          const reversedData = [...convertedData].reverse()
          const start = (page - 1) * pageSize
          const end = start + pageSize
          const paginatedData = reversedData.slice(start, end)

          setData(paginatedData)
          setTotalRecords(convertedData.length)
          setTotalPages(Math.ceil(convertedData.length / pageSize))
          setLastUpdate(new Date())
          
          console.log('✅ Open-Meteo table data loaded:', convertedData.length, 'records')
        }
      } else {
        // Kendi logger'dan veri al
        const response = await fetchTableData(from, to, page, pageSize)
        setData(response.data)
        setTotalPages(response.total_pages)
        setTotalRecords(response.total)
        setLastUpdate(new Date())
        console.log('✅ Logger table data refreshed at', new Date().toLocaleTimeString())
      }
    } catch (error) {
      console.error('Failed to load table data:', error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [page, pageSize, useExternalAPI, from, to])

  useEffect(() => {
    if (refreshTrigger) {
      loadData()
    }
  }, [refreshTrigger])

  useEffect(() => {
    if (!useExternalAPI) {
      const interval = setInterval(() => {
        console.log('🔄 Table auto-refresh triggered')
        loadData()
      }, 600000)
      
      return () => clearInterval(interval)
    }
  }, [page, pageSize, useExternalAPI, from, to])

  const baseColumns = [
    { key: 'ts_local', label: 'Timestamp' },
    { key: 'temperature', label: 'Temp (°C)', format: (v: number | null) => v?.toFixed(1) || '-' },
    { key: 'rel_humidity', label: 'Humidity (%)', format: (v: number | null) => v?.toFixed(1) || '-' },
    { key: 'abs_air_pressure', label: 'Pressure (hPa)', format: (v: number | null) => v?.toFixed(1) || '-' },
    { key: 'wind_speed', label: 'Wind (m/s)', format: (v: number | null) => v?.toFixed(1) || '-' },
    { key: 'wind_direction', label: 'Direction', format: (v: number | null) => v ? `${v.toFixed(0)}°` : '-' },
    { key: 'precip_intensity', label: 'Precipitation', format: (v: number | null) => v?.toFixed(1) || '-' },
    { key: 'snow_depth_cm', label: 'Snow (cm)', format: (v: number | null) => v?.toFixed(1) || '-' },
  ]

  const depthColumns = [
    { key: 'depth_5_00m', label: '5.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_4_75m', label: '4.75m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_4_50m', label: '4.50m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_4_25m', label: '4.25m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_4_00m', label: '4.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_3_75m', label: '3.75m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_3_50m', label: '3.50m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_3_25m', label: '3.25m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_3_00m', label: '3.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_2_75m', label: '2.75m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_2_50m', label: '2.50m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_2_25m', label: '2.25m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_2_00m', label: '2.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_1_75m', label: '1.75m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_1_50m', label: '1.50m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_1_25m', label: '1.25m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_1_00m', label: '1.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_0_75m', label: '0.75m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_0_50m', label: '0.50m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_0_25m', label: '0.25m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
    { key: 'depth_0_00m', label: '0.00m', format: (v: any) => (v != null ? Number(v).toFixed(1) : '-') },
  ]

  // Open-Meteo kullanıyorsa depth sensor'ları gösterme (verisi yok)
  const columns = (!useExternalAPI && showDepthSensors) ? [...baseColumns, ...depthColumns] : baseColumns

  const filteredData = data.filter((row) => {
    if (!searchTerm) return true
    return Object.values(row).some((value) =>
      String(value).toLowerCase().includes(searchTerm.toLowerCase())
    )
  })

  const exportCSV = () => {
    const headers = columns.map(c => c.label).join(',')
    const rows = filteredData.map(row =>
      columns.map(c => {
        const value = row[c.key as keyof TableRow]
        return value !== null ? value : '-'
      }).join(',')
    ).join('\n')
    
    const csv = `${headers}\n${rows}`
    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `meteo-data-${new Date().toISOString().split('T')[0]}.csv`
    a.click()
  }

  const getTimeSinceUpdate = () => {
    const seconds = Math.floor((Date.now() - lastUpdate.getTime()) / 1000)
    if (seconds < 60) return `${seconds}s ago`
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
    return `${Math.floor(seconds / 3600)}h ago`
  }

  return (
    <div className="neu-card p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold gradient-text">Historical Data</h2>
          <p className="text-sm text-gray-400 mt-1">
            {totalRecords.toLocaleString()} total records
            <span className="ml-2 text-primary-400">
              • Updated {getTimeSinceUpdate()}
            </span>
            {useExternalAPI && (
              <span className="ml-2 text-purple-400">
                • Source: Open-Meteo API
              </span>
            )}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
            <input
              type="text"
              placeholder="Search all columns..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="neu-input pl-10 pr-4 !py-2 text-sm w-64"
            />
          </div>

          <button
            onClick={loadData}
            disabled={loading}
            className="neu-button !p-2"
            title="Refresh table"
          >
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          </button>

          {!useExternalAPI && (
            <button
              onClick={() => setShowDepthSensors(!showDepthSensors)}
              className="neu-button !py-2 flex items-center gap-2 text-sm"
            >
              {showDepthSensors ? '➖ Hide Depth' : '➕ Show Depth'}
            </button>
          )}

          <button
            onClick={exportCSV}
            className="neu-button !py-2 flex items-center gap-2 text-sm"
          >
            <Download size={16} />
            Export CSV
          </button>
        </div>
      </div>

      {/* Üst Scroll Bar */}
      {!loading && filteredData.length > 0 && (
        <div 
          ref={topScrollRef}
          className="overflow-x-auto overflow-y-hidden custom-scrollbar mb-2"
          onScroll={(e) => {
            if (bottomScrollRef.current) {
              bottomScrollRef.current.scrollLeft = e.currentTarget.scrollLeft
            }
          }}
        >
          <div style={{ width: `${columns.length * 120}px`, height: '8px' }} />
        </div>
      )}

      {/* Alt Scroll + Tablo */}
      <div 
        ref={bottomScrollRef}
        className="overflow-x-auto custom-scrollbar"
        onScroll={(e) => {
          if (topScrollRef.current) {
            topScrollRef.current.scrollLeft = e.currentTarget.scrollLeft
          }
        }}
      >
        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="h-12 skeleton rounded-lg" />
            ))}
          </div>
        ) : filteredData.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-gray-400 text-lg">No data found</p>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-dark-200">
                {columns.map((col) => (
                  <th
                    key={col.key}
                    className="text-left py-3 px-4 text-sm font-semibold text-gray-300"
                  >
                    {col.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filteredData.map((row, idx) => (
                <motion.tr
                  key={idx}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: idx * 0.02 }}
                  className="border-b border-dark-200 hover:bg-dark-200 transition-colors"
                >
                  {columns.map((col) => (
                    <td key={col.key} className="py-3 px-4 text-sm text-gray-300">
                      {col.format
                        ? col.format(row[col.key as keyof TableRow] as any)
                        : row[col.key as keyof TableRow] || '-'}
                    </td>
                  ))}
                </motion.tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="flex items-center justify-between mt-6">
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-400">Rows per page:</span>
          <select
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value))
              setPage(1)
            }}
            className="neu-input !py-1 text-sm"
          >
            <option value={10}>10</option>
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </div>

        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-400">
            Page {page} of {totalPages}
          </span>

          <div className="flex gap-2">
            <button
              onClick={() => setPage(p => Math.max(1, p - 1))}
              disabled={page === 1}
              className="neu-button !p-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              onClick={() => setPage(p => Math.min(totalPages, p + 1))}
              disabled={page === totalPages}
              className="neu-button !p-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}