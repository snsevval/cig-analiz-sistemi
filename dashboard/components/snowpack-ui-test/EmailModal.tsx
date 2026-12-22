'use client'

import { useState } from 'react'
import {
  X,
  Send,
  FileText,
  FileCode,
  BarChart3,
  Link2,
  CheckCircle2,
} from 'lucide-react'

interface EmailModalProps {
  onClose: () => void
}

export function EmailModal({ onClose }: EmailModalProps) {
  const [selectedFiles, setSelectedFiles] = useState({
    report: true,
    smet: true,
    pro: true,
    csv: false,
    shareLink: true,
  })

  const [isSending, setIsSending] = useState(false)
  const [isSent, setIsSent] = useState(false)

  const handleToggle = (key: keyof typeof selectedFiles) => {
    setSelectedFiles(prev => ({ ...prev, [key]: !prev[key] }))
  }

  const handleSend = () => {
    setIsSending(true)
    setTimeout(() => {
      setIsSending(false)
      setIsSent(true)
      setTimeout(() => {
        onClose()
      }, 1500)
    }, 2000)
  }

  return (
    <div className="app-popup fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      {/* Backdrop */}
      <div className="absolute inset-0" onClick={onClose} />

      {/* Modal */}
      <div className="relative w-full max-w-[520px] bg-white/[0.03] backdrop-blur-xl rounded-3xl border border-white/10 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/10 bg-gradient-to-b from-black/80 via-black/40 to-transparent">
          <div>
            <h2 className="text-sm sm:text-base font-semibold text-gray-100">
              Send analysis results via email
            </h2>
            <p className="text-[11px] sm:text-xs text-gray-400 mt-0.5">
              Choose which files and links to include
            </p>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-white/5 border border-white/15 hover:bg-white/10 hover:border-white/30 flex items-center justify-center transition-all"
          >
            <X className="w-3.5 h-3.5 text-gray-300" />
          </button>
        </div>

        {/* Content */}
        <div className="px-5 py-4 space-y-4">
          {/* Recipient */}
          <div className="px-4 py-3 bg-white/[0.03] rounded-2xl border border-white/10">
            <label className="text-[11px] text-gray-400">Recipient</label>
            <div className="mt-1.5 text-xs sm:text-sm text-gray-100 font-mono">
              analyst@meteosens.io
            </div>
          </div>

          {/* File checkboxes */}
          <div className="space-y-2">
            <label className="text-[11px] text-gray-400">Attachments</label>

            <CheckboxItem
              icon={<FileText className="w-4 h-4 text-[#e5232f]" />}
              label="Report file"
              description="LLM-generated analysis (TXT/PDF)"
              checked={selectedFiles.report}
              onChange={() => handleToggle('report')}
            />

            <CheckboxItem
              icon={<FileCode className="w-4 h-4 text-[#e5232f]" />}
              label="SMET file"
              description="Meteorological forcing time series"
              checked={selectedFiles.smet}
              onChange={() => handleToggle('smet')}
            />

            <CheckboxItem
              icon={<FileText className="w-4 h-4 text-[#e5232f]" />}
              label="PRO output file"
              description="Snowpack simulation profile"
              checked={selectedFiles.pro}
              onChange={() => handleToggle('pro')}
            />

            <CheckboxItem
              icon={<BarChart3 className="w-4 h-4 text-[#e5232f]" />}
              label="Summary CSV"
              description="Tabular summary of key metrics"
              checked={selectedFiles.csv}
              onChange={() => handleToggle('csv')}
            />

            <CheckboxItem
              icon={<Link2 className="w-4 h-4 text-[#e5232f]" />}
              label="NiViz share link"
              description="Interactive visualization URL"
              checked={selectedFiles.shareLink}
              onChange={() => handleToggle('shareLink')}
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex gap-3 px-5 py-4 border-t border-white/10 bg-gradient-to-t from-black/55 via-black/30 to-transparent">
          <button
            onClick={onClose}
            disabled={isSending || isSent}
            className="flex-1 px-4 py-2.5 rounded-xl text-xs sm:text-sm text-gray-200 
                       bg-white/5 border border-white/12
                       hover:bg-white/10 hover:border-white/30
                       transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Cancel
          </button>
          <button
            onClick={handleSend}
            disabled={isSending || isSent}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 
                       rounded-xl text-xs sm:text-sm font-medium text-cyan-50
                       bg-gradient-to-r from-[#e5232f] to-[#e5232f]
                       shadow-[0_0_18px_rgba(229,35,47,0.38)]
                       hover:shadow-[0_0_26px_rgba(229,35,47,0.55)]
                       hover:-translate-y-[1px]
                       active:translate-y-0
                       transition-all disabled:opacity-70 disabled:cursor-not-allowed"
          >
            {isSent ? (
              <>
                <CheckCircle2 className="w-4 h-4" />
                Sent
              </>
            ) : isSending ? (
              <>
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Sending…
              </>
            ) : (
              <>
                <Send className="w-4 h-4" />
                Send email
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  )
}

interface CheckboxItemProps {
  icon: React.ReactNode
  label: string
  description: string
  checked: boolean
  onChange: () => void
}

function CheckboxItem({
  icon,
  label,
  description,
  checked,
  onChange,
}: CheckboxItemProps) {
  return (
    <label
      className="flex items-start gap-3 px-4 py-3 bg-white/[0.02] hover:bg-white/[0.04]
                 rounded-2xl border border-white/6 hover:border-[#e5232f]/35
                 cursor-pointer transition-all"
    >
      {/* Custom Checkbox */}
      <div className="relative flex-shrink-0 mt-0.5">
        <input
          type="checkbox"
          checked={checked}
          onChange={onChange}
          className="sr-only"
        />
        <div
          className={`w-5 h-5 rounded border-[1.5px] transition-all ${
            checked
              ? 'bg-gradient-to-br from-[#e5232f] to-[#e5232f] border-[#e5232f]'
              : 'bg-white/5 border-white/30'
          }`}
        >
          {checked && (
            <svg
              className="w-full h-full text-white"
              viewBox="0 0 20 20"
              fill="none"
              stroke="currentColor"
              strokeWidth="3"
            >
              <path
                d="M5 10l3 3 7-7"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          )}
        </div>
      </div>

      {/* Icon */}
      <div className="flex-shrink-0 w-8 h-8 rounded-xl bg-gradient-to-br from-[#e5232f]/18 to-[#e5232f]/18 flex items-center justify-center border border-[#e5232f]/30">
        {icon}
      </div>

      {/* Label and description */}
      <div className="flex-1">
        <div className="text-xs sm:text-sm text-gray-100">{label}</div>
        <div className="text-[11px] text-gray-500 mt-0.5">{description}</div>
      </div>
    </label>
  )
}
