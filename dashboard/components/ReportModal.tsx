'use client'

import { API_URL } from '@/lib/config'
import { X, Download, FileText, BarChart3 } from 'lucide-react'

interface ReportModalProps {
  reportData: any
  onClose: () => void
}

export function ReportModal({ reportData, onClose }: ReportModalProps) {
  const handleDownload = () => {
    const url = `${API_URL}${reportData.pdf_url}`
    window.open(url, '_blank')
  }

  const analysis = reportData.analysis || {}
  const riskLevel: string = analysis.risk_level || 'BİLİNMİYOR'
  const dominantTypes: string[] = analysis.dominant_types || []

  // Risk color (supports both TR & EN labels if later needed)
  const getRiskColor = (risk: string) => {
    switch (risk.toUpperCase()) {
      case 'ÇOK YÜKSEK':
      case 'VERY HIGH':
        return 'text-red-400 bg-red-500/5 border-red-500/40'
      case 'YÜKSEK':
      case 'HIGH':
        return 'text-orange-300 bg-orange-500/5 border-orange-500/35'
      case 'ORTA':
      case 'MEDIUM':
        return 'text-yellow-300 bg-yellow-500/5 border-yellow-500/35'
      case 'DÜŞÜK':
      case 'LOW':
        return 'text-emerald-300 bg-emerald-500/5 border-emerald-500/35'
      default:
        return 'text-gray-300 bg-white/5 border-white/10'
    }
  }

  const veryHighPerc =
    typeof analysis.very_high_risk_percentage === 'number'
      ? `${analysis.very_high_risk_percentage.toFixed(1)}%`
      : '—'
  const highPerc =
    typeof analysis.high_risk_percentage === 'number'
      ? `${analysis.high_risk_percentage.toFixed(1)}%`
      : '—'

  return (
    <div className="app-popup fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      {/* Backdrop */}
      <div className="absolute inset-0" onClick={onClose} />

      {/* Modal Card */}
      <div className="relative bg-white/[0.03] backdrop-blur-xl rounded-3xl border border-white/10 shadow-2xl w-full max-w-[520px] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/10 bg-gradient-to-b from-black/80 via-black/40 to-transparent">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-purple-500/40 to-pink-500/40 flex items-center justify-center border border-purple-400/60 shadow-[0_0_16px_rgba(229,35,47,0.45)]">
              <FileText size={18} className="text-white" />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-semibold text-gray-100">
                Snowpack Risk Report Ready
              </h2>
              <p className="text-[11px] sm:text-xs text-gray-400">
                AI-assisted avalanche risk assessment summary
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-white/5 border border-white/15 hover:bg-red-500/20 hover:border-red-400/50 flex items-center justify-center transition-all"
          >
            <X size={16} className="text-gray-100" />
          </button>
        </div>

        {/* Content */}
        <div className="px-5 py-4 space-y-4 text-[13px]">
          {/* File Info */}
          <div className="bg-white/4 rounded-2xl px-4 py-3 border border-white/10">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-[11px] text-gray-400">File name</span>
              <span className="text-[11px] sm:text-xs text-gray-100 font-mono truncate max-w-[220px] text-right">
                {reportData.pdf_filename}
              </span>
            </div>
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-[11px] text-gray-400">Station</span>
              <span className="text-xs text-gray-100">
                {reportData.station_name}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-gray-400">Date range</span>
              <span className="text-xs text-gray-100">
                {reportData.date_range}
              </span>
            </div>
          </div>

          {/* Risk Level */}
          <div className={`rounded-2xl px-4 py-3 border ${getRiskColor(riskLevel)}`}>
            <div className="flex items-center gap-2 mb-2">
              <BarChart3 size={16} />
              <span className="text-xs font-semibold tracking-wide uppercase">
                Risk Level
              </span>
            </div>
            <p className="text-lg font-semibold tracking-wide">
              {riskLevel}
            </p>
            <div className="mt-3 space-y-1.5 text-[11px] text-gray-200/90">
              <div className="flex justify-between">
                <span>Very high risk</span>
                <span className="font-semibold">{veryHighPerc}</span>
              </div>
              <div className="flex justify-between">
                <span>High risk</span>
                <span className="font-semibold">{highPerc}</span>
              </div>
            </div>
          </div>

          {/* Dominant Snow Types */}
          {dominantTypes.length > 0 && (
            <div className="bg-white/4 rounded-2xl px-4 py-3 border border-white/10">
              <h3 className="text-xs font-semibold text-gray-100 mb-1.5">
                Dominant snow types
              </h3>
              <ul className="space-y-0.5">
                {dominantTypes.slice(0, 5).map((type, index) => (
                  <li
                    key={index}
                    className="text-[11px] text-gray-300 leading-relaxed"
                  >
                    • {type}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* AI Info */}
          <div className="bg-gradient-to-r from-purple-500/10 to-pink-500/10 rounded-2xl px-4 py-3 border border-purple-500/35">
            <p className="text-[11px] text-purple-200">
              This report was generated by{' '}
              <span className="font-semibold">
                {reportData.agents_used} AI agent(s)
              </span>
              .
            </p>
            <p className="text-[11px] text-gray-300 mt-1">
              {reportData.quality} • 7 pages • Academic PDF format
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="px-5 py-4 border-t border-white/10 bg-gradient-to-t from-black/55 via-black/30 to-transparent">
          <button
            onClick={handleDownload}
            className="w-full flex items-center justify-center gap-2 px-4 py-2.5 
                       rounded-xl text-xs sm:text-sm font-medium text-fuchsia-50
                       bg-white/5 backdrop-blur-xl
                       border border-fuchsia-400/40
                       shadow-[0_0_16px_rgba(232,121,249,0.28)]
                       hover:bg-fuchsia-500/15 hover:border-fuchsia-300/80
                       hover:shadow-[0_0_26px_rgba(232,121,249,0.45)]
                       hover:-translate-y-[1px]
                       active:translate-y-0
                       transition-all duration-200"
          >
            <Download size={16} className="opacity-80" />
            <span>Download PDF Report</span>
          </button>
        </div>
      </div>
    </div>
  )
}
