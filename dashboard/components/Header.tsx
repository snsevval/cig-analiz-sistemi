'use client'

import React, { useState } from 'react'
import { motion } from 'framer-motion'
import {
  Search,
  Sun,
  Moon,
  Bell,
  User,
  Menu,
  Calendar,
  Wifi,
  WifiOff,
} from 'lucide-react'
import { useTheme } from '@/contexts/ThemeContext'
import { LogOut /* diğer ikonlar */ } from "lucide-react"


interface HeaderProps {
  toggleSidebar: () => void
  connectionStatus: 'connected' | 'disconnected' | 'checking'
  lastUpdate?: Date
}

export default function Header({
  toggleSidebar,
  connectionStatus,
  lastUpdate,
}: HeaderProps) {
  const { theme, toggleTheme } = useTheme()
  const [showNotifications, setShowNotifications] = useState(false)

  const getTimeSinceUpdate = () => {
    if (!lastUpdate) return 'Never'
    
    const seconds = Math.floor((Date.now() - lastUpdate.getTime()) / 1000)
    
    if (seconds < 60) return `${seconds}s ago`
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
    return `${Math.floor(seconds / 3600)}h ago`
  }

   // ⭐ ÇIKIŞ FONKSİYONU BURADA
  function handleLogout() {
    if (typeof window !== "undefined") {
      localStorage.removeItem("meteosens-auth") // login'de set ettiğin key
      window.location.href = "/login"           // login sayfasına dön
    }
  }

  return (
    <header className="bg-[#0B1220]  shadow-neu-md sticky top-0 z-30">
      <div className="h-full px-4 flex items-center justify-between gap-4">
        {/* Left: Mobile Menu + Search */}
        <div className="flex items-center gap-4 flex-1">
          {/* Mobile Menu Toggle */}
          <button
            onClick={toggleSidebar}
            className="neu-button !p-2 lg:hidden"
            aria-label="Toggle menu"
          >
            <Menu size={20} />
          </button>

          {/* Search Bar */}
          <div className="relative hidden md:block flex-1 max-w-md">
            <Search
              className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
              size={18}
            />
            <input
              type="text"
              placeholder="Search sensors, data..."
              className="neu-input w-full pl-10 pr-4 !py-2 text-sm"
            />
          </div>
        </div>

        {/* Center: Breadcrumb (hidden on mobile) */}
        <div className="hidden lg:flex items-center gap-2 text-sm text-gray-400">
          <span className="text-primary-400">Dashboard</span>
          <span>/</span>
          <span>Overview</span>
        </div>

        {/* Right: Actions */}
        <div className="flex items-center gap-2">
          {/* Connection Status */}
          <motion.div
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            className="neu-card px-3 py-2 flex items-center gap-2"
          >
            {connectionStatus === 'connected' ? (
              <>
                <motion.div
                  animate={{ scale: [1, 1.2, 1] }}
                  transition={{ duration: 2, repeat: Infinity }}
                >
                  <Wifi className="text-accent-green" size={16} />
                </motion.div>
                <div className="hidden sm:block">
                  <p className="text-xs text-gray-400">Last update</p>
                  <p className="text-xs font-semibold text-white">
                    {getTimeSinceUpdate()}
                  </p>
                </div>
              </>
            ) : connectionStatus === 'disconnected' ? (
              <>
                <WifiOff className="text-accent-red" size={16} />
                <div className="hidden sm:block">
                  <p className="text-xs text-gray-400">Disconnected</p>
                </div>
              </>
            ) : (
              <>
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
                >
                  <Wifi className="text-accent-orange" size={16} />
                </motion.div>
                <div className="hidden sm:block">
                  <p className="text-xs text-gray-400">Checking...</p>
                </div>
              </>
            )}
          </motion.div>

          {/* Date Range Picker */}
          <button className="neu-button !p-2 hidden md:flex" aria-label="Date range">
            <Calendar size={18} />
          </button>

          {/* Theme Toggle */}
          <button
            onClick={toggleTheme}
            className="neu-button !p-2"
            aria-label="Toggle theme"
          >
            <motion.div
              initial={false}
              animate={{ rotate: theme === 'dark' ? 0 : 180 }}
              transition={{ duration: 0.3 }}
            >
              {theme === 'dark' ? <Moon size={18} /> : <Sun size={18} />}
            </motion.div>
          </button>

          {/* Notifications */}
          <div className="relative">
            <button
              onClick={() => setShowNotifications(!showNotifications)}
              className="neu-button !p-2 relative"
              aria-label="Notifications"
            >
              <Bell size={18} />
              <span className="absolute top-0 right-0 w-2 h-2 bg-accent-red rounded-full"></span>
            </button>

            {/* Notifications Dropdown */}
            {showNotifications && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="absolute right-0 mt-2 w-80 neu-card p-4 shadow-neu-lg"
              >
                <h3 className="text-sm font-bold mb-3">Notifications</h3>
                <div className="space-y-2">
                  <div className="p-3 rounded-lg bg-dark-200 hover:bg-dark-100 transition-colors cursor-pointer">
                    <p className="text-sm text-white">High wind speed detected</p>
                    <p className="text-xs text-gray-400 mt-1">5 minutes ago</p>
                  </div>
                  <div className="p-3 rounded-lg bg-dark-200 hover:bg-dark-100 transition-colors cursor-pointer">
                    <p className="text-sm text-white">Snow depth increased</p>
                    <p className="text-xs text-gray-400 mt-1">1 hour ago</p>
                  </div>
                  <div className="p-3 rounded-lg bg-dark-200 hover:bg-dark-100 transition-colors cursor-pointer">
                    <p className="text-sm text-white">Temperature dropped below 0°C</p>
                    <p className="text-xs text-gray-400 mt-1">2 hours ago</p>
                  </div>
                </div>
                <button className="w-full mt-3 neu-button text-sm">View all</button>
              </motion.div>
            )}
          </div>

          {/* User / Logout */}
          <button
            className="neu-button !p-2"
            aria-label="Logout"
            onClick={handleLogout}   // ⭐ çıkış burada
          >
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </header>
  )
}
