'use client'

import React from 'react'
import { motion } from 'framer-motion'
import { LucideIcon, TrendingUp, TrendingDown, Minus } from 'lucide-react'

interface MetricCardProps {
  title: string
  value: string | number
  unit?: string
  icon: LucideIcon
  trend?: {
    value: number
    isPositive: boolean
  }
  gradient: string
  delay?: number
  sparklineData?: number[]
}

export default function MetricCard({
  title,
  value,
  unit = '',
  icon: Icon,
  trend,
  gradient,
  delay = 0,
  sparklineData,
}: MetricCardProps) {
  const getTrendIcon = () => {
    if (!trend) return <Minus size={16} />
    if (trend.value === 0) return <Minus size={16} />
    return trend.isPositive ? <TrendingUp size={16} /> : <TrendingDown size={16} />
  }

  const getTrendColor = () => {
    if (!trend) return 'text-gray-400'
    if (trend.value === 0) return 'text-gray-400'
    return trend.isPositive ? 'text-accent-green' : 'text-accent-red'
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ scale: 1.02 }}
      className="neu-card p-6 relative overflow-hidden group"
    >
      {/* Background Gradient Overlay */}
      <div
        className={`absolute inset-0 opacity-0 group-hover:opacity-10 transition-opacity duration-300 ${gradient}`}
      />

      {/* Header */}
      <div className="flex items-start justify-between mb-4 relative z-10">
        <div>
          <p className="text-sm text-gray-400 font-medium">{title}</p>
          <div className="flex items-baseline gap-1 mt-2">
            <motion.span
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ type: 'spring', stiffness: 200, delay: delay + 0.2 }}
              className="text-3xl font-bold text-white"
            >
              {typeof value === 'number' ? value.toFixed(1) : value}
            </motion.span>
            <span className="text-lg text-gray-400">{unit}</span>
          </div>
        </div>

        {/* Icon */}
        <motion.div
          initial={{ rotate: -180, opacity: 0 }}
          animate={{ rotate: 0, opacity: 1 }}
          transition={{ duration: 0.5, delay: delay + 0.1 }}
          className={`w-14 h-14 rounded-2xl ${gradient} shadow-neu-sm flex items-center justify-center`}
        >
          <Icon className="text-white" size={28} />
        </motion.div>
      </div>

      {/* Trend */}
      {trend && (
        <motion.div
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: delay + 0.3 }}
          className={`flex items-center gap-1 text-sm ${getTrendColor()}`}
        >
          {getTrendIcon()}
          <span className="font-semibold">
            {Math.abs(trend.value).toFixed(1)}%
          </span>
          <span className="text-gray-400">vs last period</span>
        </motion.div>
      )}

      {/* Mini Sparkline */}
      {sparklineData && sparklineData.length > 0 && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: delay + 0.4 }}
          className="mt-4 h-12 flex items-end gap-1"
        >
          {sparklineData.map((value, index) => {
            const maxValue = Math.max(...sparklineData)
            const height = (value / maxValue) * 100
            
            return (
              <motion.div
                key={index}
                initial={{ height: 0 }}
                animate={{ height: `${height}%` }}
                transition={{ delay: delay + 0.5 + index * 0.02, duration: 0.3 }}
                className="flex-1 bg-gradient-to-t from-primary-500/50 to-primary-400/30 rounded-t"
              />
            )
          })}
        </motion.div>
      )}

      {/* Animated border on hover */}
      <motion.div
        className="absolute inset-0 rounded-2xl"
        initial={{ opacity: 0 }}
        whileHover={{ opacity: 1 }}
        transition={{ duration: 0.3 }}
        style={{
          background: `linear-gradient(90deg, ${gradient})`,
          padding: '2px',
          WebkitMask: 'linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)',
          WebkitMaskComposite: 'xor',
          maskComposite: 'exclude',
        }}
      />
    </motion.div>
  )
}
