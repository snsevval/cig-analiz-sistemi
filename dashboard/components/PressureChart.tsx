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
import { Gauge } from 'lucide-react'

interface PressureChartProps {
  useExternalAPI?: boolean
  // Sensör verisinin aralığı ("YYYY-MM-DD HH:MM:SS")
  from?: string
  to?: string
}

export default function PressureChart({ useExternalAPI = false, from, to }: PressureChartProps) {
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

            // Pressure verisini formatla
            const formatted = hourlyData.time.map((time: string, index: number) => ({
              timestamp: new Date(time).toLocaleString('en-US', {
                month: 'short',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit'
              }),
              value: hourlyData.surface_pressure ? hourlyData.surface_pressure[index] : null
            })).filter((item: any) => item.value !== null)

            setData(formatted)
          }
        } else {
          // Kendi logger'dan veri al
          const result = await fetchTimeSeries('pressure', from, to, 10000, true)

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
        console.error('Failed to load pressure data:', error)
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
          <p className="text-lg font-bold text-green-400">
            {payload[0].value.toFixed(1)} hPa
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
      transition={{ delay: 0.6 }}
      className="neu-card p-6"
    >
      <div className="flex items-center gap-3 mb-4">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-green-500 to-teal-500 flex items-center justify-center">
          <Gauge className="text-white" size={20} />
        </div>
        <h3 className="text-lg font-bold">Pressure</h3>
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
              />
              <Tooltip content={<CustomTooltip />} />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#10b981"
                strokeWidth={2}
                dot={{ fill: '#10b981', r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </motion.div>
  )
}