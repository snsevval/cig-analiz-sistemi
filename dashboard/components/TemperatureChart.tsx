'use client'

import React, { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { fetchTimeSeries } from '@/lib/api'
import { Thermometer } from 'lucide-react'

interface ChartData {
  timestamp: string
  value: number
}

interface TemperatureChartProps {
  useExternalAPI?: boolean
  // Sensör verisinin aralığı ("YYYY-MM-DD HH:MM:SS")
  from?: string
  to?: string
}

export default function TemperatureChart({ useExternalAPI = false, from, to }: TemperatureChartProps) {
  const [data, setData] = useState<ChartData[]>([])
  const [loading, setLoading] = useState(true)
  const [timeRange, setTimeRange] = useState<'period' | '1d' | '7d' | '30d'>('period')

  const loadData = async () => {
    try {
      setLoading(true)

      if (useExternalAPI) {
        // Open-Meteo verisini session storage'dan al
        const externalData = sessionStorage.getItem('externalAPIData')
        
        if (externalData) {
          const parsed = JSON.parse(externalData)
          const hourlyData = parsed.data.hourly

         const formatted = hourlyData.time.map((time: string, index: number) => {
        const date = new Date(time)
        const month = date.toLocaleDateString('tr-TR', { month: 'short' })
        const day = date.getDate().toString().padStart(2, '0')
        const hour = date.getHours().toString().padStart(2, '0')
        return {
          timestamp: `${day} ${month} ${hour}:00`,
          value: hourlyData.temperature_2m[index]
        }
      }).filter((item: any) => item.value !== null)

          setData(formatted)
        }
      } else {
        // Kendi logger'dan veri al
        // Varsayılan: seçilen dönem. Butonlar dönemin sonundan geriye bakar.
        let start = from
        if (timeRange !== 'period' && to) {
          const days = timeRange === '1d' ? 1 : timeRange === '7d' ? 7 : 30
          const [day, time] = to.split(' ')
          const d = new Date(`${day}T00:00:00Z`)
          d.setUTCDate(d.getUTCDate() - days)
          start = `${d.toISOString().slice(0, 10)} ${time}`
        }

        const result = await fetchTimeSeries('temperature', start, to, 10000, true)

        // Format timestamp for display
        const formatted = result.map((item) => ({
          timestamp: new Date(item.timestamp).toLocaleDateString('tr-TR', {
            day: '2-digit',
            month: 'short',
            hour: '2-digit',
            minute: '2-digit',
          }),
          value: item.value,
        }))

        setData(formatted)
      }
    } catch (error) {
      console.error('Failed to load temperature data:', error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timeRange, useExternalAPI, from, to])

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="neu-card p-3 shadow-neu-lg">
          <p className="text-sm text-gray-400">{payload[0].payload.timestamp}</p>
          <p className="text-lg font-bold text-primary-400">
            {payload[0].value.toFixed(1)}°C
          </p>
        </div>
      )
    }
    return null
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.4 }}
      className="neu-card p-6"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div>
            <h3 className="text-xl font-bold gradient-text">Sıcaklık</h3>
            <p className="text-sm text-gray-400">Zaman serisi</p>
          </div>
        </div>

        {/* Time Range Selector - Sadece kendi logger için */}
        {!useExternalAPI && (
          <div className="flex gap-2">
            <button
              onClick={() => setTimeRange('1d')}
              className={`neu-button !p-2 !px-4 text-xs ${
                timeRange === '1d' ? 'bg-primary-500/20 text-primary-400' : ''
              }`}
            >
              1G
            </button>
            <button
              onClick={() => setTimeRange('7d')}
              className={`neu-button !p-2 !px-4 text-xs ${
                timeRange === '7d' ? 'bg-primary-500/20 text-primary-400' : ''
              }`}
            >
              7G
            </button>
            <button
              onClick={() => setTimeRange('30d')}
              className={`neu-button !p-2 !px-4 text-xs ${
                timeRange === '30d' ? 'bg-primary-500/20 text-primary-400' : ''
              }`}
            >
              30G
            </button>
          </div>
        )}
      </div>

      {/* Chart */}
      <div className="h-80">
        {loading ? (
          <div className="h-full flex items-center justify-center">
            <div className="skeleton h-full w-full rounded-lg" />
          </div>
        ) : data.length === 0 ? (
          <div className="h-full flex items-center justify-center">
            <p className="text-gray-400">Veri yok</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data}>
              <defs>
                <linearGradient id="temperatureGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#e5232f" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#e5232f" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.07)" />
              <XAxis
                dataKey="timestamp"
                stroke="rgba(255,255,255,0.25)"
                tick={{ fill: 'rgba(220,220,228,0.85)', fontSize: 12 }}
              />
              <YAxis
                stroke="rgba(255,255,255,0.25)"
                tick={{ fill: 'rgba(220,220,228,0.85)', fontSize: 12 }}
                label={{
                  value: 'Sıcaklık (°C)',
                  angle: -90,
                  position: 'insideLeft',
                  style: { fill: 'rgba(220,220,228,0.85)' },
                }}
              />
              <Tooltip content={<CustomTooltip />} />
              <Area
                type="monotone"
                dataKey="value"
                stroke="#e5232f"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#temperatureGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </motion.div>
  )
}