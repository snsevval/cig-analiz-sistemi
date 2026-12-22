'use client'

import { API_URL } from '@/lib/config'
import { useState } from 'react'
import { X, Maximize2, Minimize2 } from 'lucide-react'

interface NivizViewerProps {
  simulationId: string
  onClose: () => void
}

export function NivizViewer({ simulationId, onClose }: NivizViewerProps) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  
  // PRO dosyasının URL'i
  const proFileUrl = `${API_URL}/api/snowpack/pro/${simulationId}`
  
  // NIViz'in PRO dosyasını otomatik yüklemesi için URL
  const nivizUrl = `https://run.niviz.org/?file=${encodeURIComponent(proFileUrl)}`

  return (
    <div className={`app-popup fixed inset-0 z-[9999] flex items-center justify-center ${isFullscreen ? 'p-0' : 'p-4'}`}>
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/80 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* Modal */}
      <div className={`relative bg-gray-900 rounded-xl shadow-2xl overflow-hidden ${
        isFullscreen ? 'w-full h-full' : 'w-[95vw] h-[90vh]'
      }`}>
        {/* Header */}
        <div className="absolute top-0 left-0 right-0 z-10 bg-gradient-to-b from-gray-900 to-transparent p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center">
              <span className="text-white font-bold">N</span>
            </div>
            <div>
              <h2 className="text-lg font-bold text-white">NIViz Viewer</h2>
              <p className="text-xs text-gray-400">Interactive snowpack visualization</p>
            </div>
          </div>
          
          <div className="flex gap-2">
            {/* Fullscreen Toggle */}
            <button
              onClick={() => setIsFullscreen(!isFullscreen)}
              className="w-10 h-10 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center transition-all"
            >
              {isFullscreen ? (
                <Minimize2 size={18} className="text-white" />
              ) : (
                <Maximize2 size={18} className="text-white" />
              )}
            </button>
            
            {/* Close Button */}
            <button
              onClick={onClose}
              className="w-10 h-10 rounded-lg bg-white/10 hover:bg-red-500/20 flex items-center justify-center transition-all"
            >
              <X size={18} className="text-white" />
            </button>
          </div>
        </div>

        {/* Loading Overlay */}
        {isLoading && (
          <div className="absolute inset-0 z-20 bg-gray-900 flex items-center justify-center">
            <div className="text-center">
              <div className="w-16 h-16 border-4 border-cyan-500/30 border-t-cyan-500 rounded-full animate-spin mx-auto mb-4" />
              <p className="text-white font-semibold">Loading NIViz...</p>
              <p className="text-gray-400 text-sm mt-2">Please wait while the visualization loads</p>
            </div>
          </div>
        )}

        {/* NIViz Iframe */}
        <iframe
          src={nivizUrl}
          className="w-full h-full border-0"
          onLoad={() => setIsLoading(false)}
          title="NIViz Snowpack Viewer"
          sandbox="allow-same-origin allow-scripts allow-forms"
        />
      </div>
    </div>
  )
}
