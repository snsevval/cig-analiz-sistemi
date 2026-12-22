'use client'

import React, { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from 'recharts'
import { Wind } from 'lucide-react'
import { fetchTimeSeries } from '@/lib/api'

const DIRECTIONS = [
  { name: 'N', min: 337.5, max: 22.5, color: '#d9a5a8' },
  { name: 'NE', min: 22.5, max: 67.5, color: '#6b0a13' },
  { name: 'E', min: 67.5, max: 112.5, color: '#b3121c' },
  { name: 'SE', min: 112.5, max: 157.5, color: '#e8590c' },
  { name: 'S', min: 157.5, max: 202.5, color: '#d9480f' },
  { name: 'SW', min: 202.5, max: 247.5, color: '#f08c3a' },
  { name: 'W', min: 247.5, max: 292.5, color: '#f2b880' },
  { name: 'NW', min: 292.5, max: 337.5, color: '#9b9ba5' },
]

interface WindRoseChartProps {
  useExternalAPI?: boolean
  // Sensör verisinin aralığı ("YYYY-MM-DD HH:MM:SS")
  from?: string
  to?: string
}

export default function WindRoseChart({ useExternalAPI = false, from, to }: WindRoseChartProps) {
  const [data, setData] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const loadData = async () => {
      try {
        setLoading(true)
        
        let degrees: (number | null)[] = []
        if (useExternalAPI) {
          // Open-Meteo verisini session storage'dan al
          const externalData = sessionStorage.getItem('externalAPIData')
          if (externalData) degrees = JSON.parse(externalData).data.hourly.wind_direction_10m
        } else {
          const result = await fetchTimeSeries('wind_direction', from, to, 10000, true)
          degrees = result.map((item) => item.value)
        }

        // Her ölçümü 45°'lik 8 yönden birine say (DIRECTIONS kuzeyden saat yönünde sıralı)
        const counts = DIRECTIONS.map(() => 0)
        degrees.forEach((degree) => {
          if (degree !== null) counts[Math.floor(((degree + 22.5) % 360) / 45)]++
        })

        setData(
          DIRECTIONS
            .map((dir, i) => ({ name: dir.name, value: counts[i], color: dir.color }))
            .filter((d) => d.value > 0)
        )
      } catch (error) {
        console.error('Failed to load wind data:', error)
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
          <p className="text-sm text-gray-400">{payload[0].name}</p>
          <p className="text-lg font-bold" style={{ color: payload[0].payload.color }}>
            {payload[0].value} saat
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
        <div>
          <h3 className="text-lg font-bold">Rüzgâr Yönü</h3>
          <p className="text-xs text-gray-400">Yönlere göre dağılım</p>
        </div>
      </div>

      <div className="h-80">
        {loading ? (
          <div className="skeleton h-full rounded-lg" />
        ) : data.length === 0 ? (
          <div className="h-full flex items-center justify-center">
            <p className="text-gray-400">Veri yok</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                cx="50%"
                cy="50%"
                innerRadius={46}
                outerRadius={74}
                paddingAngle={2}
                dataKey="value"
                label={({ name, percent, x, y, textAnchor }: any) => (
                  <text x={x} y={y} textAnchor={textAnchor} dominantBaseline="central" fill="#2a2a30" fontSize={12}>
                    {`${name}: %${(percent * 100).toFixed(0)}`}
                  </text>
                )}
              >
                {data.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
              <Legend
                verticalAlign="bottom"
                height={36}
                iconType="circle"
                formatter={(value, entry: any) => (
                  <span className="text-gray-300 text-sm">{value}</span>
                )}
              />
            </PieChart>
          </ResponsiveContainer>
        )}
      </div>
    </motion.div>
  )
}