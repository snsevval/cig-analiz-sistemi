'use client'

interface LoadingModalProps {
  isOpen: boolean
  message?: string
}

export function LoadingModal({
  isOpen,
  message = 'This may take a few seconds...',
}: LoadingModalProps) {
  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm">
      {/* Card */}
      <div className="bg-white/[0.03] backdrop-blur-xl rounded-3xl border border-white/10 p-8 shadow-2xl w-[500px] max-w-full">
        <div className="text-center mb-6">
          {/* Spinner */}
          <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-[#00E5FF]/20 to-[#00BFA5]/20 flex items-center justify-center border border-[#00E5FF]/30">
            <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-[#00E5FF]" />
          </div>

          {/* Title + Subtitle */}
          <h3 className="text-xl font-semibold text-gray-200 mb-2">
            Generating NIViz Preview
          </h3>
          <p className="text-sm text-gray-400">
            {message}
          </p>
        </div>

        {/* Steps */}
        <div className="space-y-3 text-sm">
          <div className="flex items-center gap-3 text-[#E0F7FA]">
            <span className="inline-flex h-2.5 w-2.5 rounded-full bg-[#00E5FF] shadow-[0_0_8px_rgba(0,229,255,0.7)]" />
            <span>Opening NIViz visualization tool</span>
          </div>

          <div className="flex items-center gap-3 text-gray-400">
            <span className="inline-flex h-2.5 w-2.5 rounded-full bg-gray-600" />
            <span>Loading Snowpack profile data</span>
          </div>

          <div className="flex items-center gap-3 text-gray-400">
            <span className="inline-flex h-2.5 w-2.5 rounded-full bg-gray-600" />
            <span>Generating preview screenshot</span>
          </div>
        </div>
      </div>
    </div>
  )
}
