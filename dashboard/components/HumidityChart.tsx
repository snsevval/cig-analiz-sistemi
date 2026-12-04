'use client'

import React, { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { fetchTimeSeries } from '@/lib/api'
import { Droplets } from 'lucide-react'

interface HumidityChartProps {
  refreshTrigger?: Date
  useExternalAPI?: boolean
  // Sensör verisinin aralığı ("YYYY-MM-DD HH:MM:SS")
  from?: string
  to?: string
}

export default function HumidityChart({ refreshTrigger, useExternalAPI = false, from, to }: HumidityChartProps) {
  const [data, setData] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const loadData = async () => {
      try {
        setLoading(true)

        if (useExternalAPI) {
          // Open-Meteo verisini session storage'dan al
          const externalData = sessionStorage.getItem('externalAPIData')
          
          if (externalData) {
            const parsed = JSON.parse(externalData)
            const hourlyData = parsed.data.hourly

            // Humidity verisini formatla
            const formatted = hourlyData.time.map((time: string, index: number) => ({
              timestamp: new Date(time).toLocaleString('en-US', {
                month: 'short',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
              }),
              value: hourlyData.relative_humidity_2m[index]
            })).filter((item: any) => item.value !== null)

            setData(formatted)
          }
        } else {
          // Kendi logger'dan veri al
          const result = await fetchTimeSeries('humidity', from, to, 10000, true)

          const formatted = result.map((item) => ({
            timestamp: new Date(item.timestamp).toLocaleDateString('tr-TR', {
              day: '2-digit',
              month: 'short',
            }),
            value: item.value,
          }))

          setData(formatted)
        }
      } catch (error) {
        console.error('Failed to load humidity data:', error)
      } finally {
        setLoading(false)
      }
    }

    loadData()
  }, [useExternalAPI, from, to])

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="neu-card p-3 shadow-neu-lg">
          <p className="text-sm text-gray-400">{payload[0].payload.timestamp}</p>
          <p className="text-lg font-bold text-blue-400">
            {payload[0].value.toFixed(1)}%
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
      transition={{ delay: 0.5 }}
      className="neu-card p-6"
    >
      <div className="flex items-center gap-3 mb-4">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-purple-600 flex items-center justify-center">
          <Droplets className="text-white" size={20} />
        </div>
        <h3 className="text-lg font-bold">Humidity</h3>
        {useExternalAPI && (
          <span className="text-xs px-2 py-1 rounded bg-purple-500/20 text-purple-400">
            Open-Meteo
          </span>
        )}
      </div>

      <div className="h-64">
        {loading ? (
          <div className="skeleton h-full rounded-lg" />
        ) : data.length === 0 ? (
          <div className="h-full flex items-center justify-center">
            <p className="text-gray-400">No data</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="timestamp"
                stroke="#64748b"
                tick={{ fill: '#94a3b8', fontSize: 11 }}
              />
              <YAxis
                stroke="#64748b"
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                domain={[0, 100]}
              />
              <Tooltip content={<CustomTooltip />} />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#8b5cf6"
                strokeWidth={2}
                dot={{ fill: '#8b5cf6', r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </motion.div>
  )
}