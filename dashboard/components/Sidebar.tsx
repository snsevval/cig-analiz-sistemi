'use client'

import React, { useState } from 'react'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutGrid,
  Radio,
  BarChart3,
  Database,
  Mountain,
  Settings2,
  ChevronDown,
  Menu,
  X,
  LineChart,
  CloudRain,
  Zap,
  Bell,
  Palette,
  RefreshCw,
  LogOut,
} from 'lucide-react'

interface MenuItem {
  icon: React.ReactNode
  label: string
  href?: string
  subItems?: MenuItem[]
}

const menuItems: MenuItem[] = [
  {
    icon: <LayoutGrid size={18} />,
    label: 'Dashboard',
    href: '/',
  },
  {
    icon: <Radio size={18} />,
    label: 'Real-time Data',
    subItems: [
      { icon: <Zap size={16} />, label: 'Live Metrics', href: '/realtime/metrics' },
      { icon: <CloudRain size={16} />, label: 'Current Conditions', href: '/realtime/conditions' },
    ],
  },
  {
    icon: <BarChart3 size={18} />,
    label: 'Analytics',
    subItems: [
      { icon: <LineChart size={16} />, label: 'Station Selection', href: '/analytics' },
      { icon: <BarChart3 size={16} />, label: 'Weather Analysis', href: '/analytics/weather-analysis' },
      { icon: <BarChart3 size={16} />, label: 'Snowpack Analysis', href: '/analytics/snowpack-analysis' },
    ],
  },
  {
    icon: <Database size={18} />,
    label: 'Historical Data',
    href: '/history',
  },
  {
    icon: <Mountain size={18} />,
    label: 'Station Planner',
    href: '/station-planner',
  },
  {
    icon: <Settings2 size={18} />,
    label: 'Settings',
    subItems: [
      { icon: <Palette size={16} />, label: 'Theme', href: '/settings/theme' },
      { icon: <RefreshCw size={16} />, label: 'Refresh Rate', href: '/settings/refresh' },
      { icon: <Bell size={16} />, label: 'Alerts', href: '/settings/alerts' },
    ],
  },
]

interface SidebarProps {
  isOpen: boolean
  toggleSidebar: () => void
}

export default function Sidebar({ isOpen, toggleSidebar }: SidebarProps) {
  const pathname = usePathname()
  const router = useRouter()
  const [expandedItems, setExpandedItems] = useState<string[]>(['Real-time Data'])

  const toggleExpand = (label: string) => {
    setExpandedItems((prev) =>
      prev.includes(label) ? prev.filter((item) => item !== label) : [...prev, label]
    )
  }

  const isActive = (href: string) => pathname === href

  const isParentActive = (item: MenuItem) => {
    if (item.href && pathname === item.href) return true
    if (item.subItems) {
      return item.subItems.some((sub) => sub.href && pathname === sub.href)
    }
    return false
  }

  const handleLogout = () => {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('authToken')
      sessionStorage.removeItem('authToken')
    }
    router.push('/login')
  }

  return (
    <>
      {/* Mobile overlay with blur */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-slate-950/40 backdrop-blur-md z-40 lg:hidden"
            onClick={toggleSidebar}
          />
        )}
      </AnimatePresence>

      {/* Sidebar - ICE CUBE STYLE */}
      <motion.aside
        initial={false}
        animate={{
          width: isOpen ? 280 : 88,
        }}
        transition={{ duration: 0.4, ease: [0.34, 1.56, 0.64, 1] }}
        className={`
          fixed left-0 top-0 min-h-screen z-50
          bg-gradient-to-br from-cyan-950/30 via-slate-900/40 to-blue-950/30
          backdrop-blur-2xl
          border-r border-cyan-400/20
          shadow-[0_8px_32px_rgba(6,182,212,0.12),inset_0_1px_0_rgba(255,255,255,0.05)]
          flex flex-col
          overflow-hidden
          lg:relative
          before:absolute before:inset-0 before:bg-gradient-to-b 
          before:from-white/[0.02] before:to-transparent before:pointer-events-none
        `}
        style={{
          backgroundImage: `
            radial-gradient(at 20% 10%, rgba(6, 182, 212, 0.08) 0px, transparent 50%),
            radial-gradient(at 80% 90%, rgba(59, 130, 246, 0.06) 0px, transparent 50%)
          `,
        }}
      >
        {/* Animated ice crystals background */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none opacity-30">
          <div className="absolute top-[10%] left-[15%] w-32 h-32 bg-cyan-400/5 rounded-full blur-3xl animate-pulse" />
          <div className="absolute bottom-[20%] right-[10%] w-40 h-40 bg-blue-400/5 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1s' }} />
        </div>

        {/* Header - ICE CUBE */}
        <div className="relative px-4 pt-6 pb-4 border-b border-cyan-400/10">
          {isOpen ? (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className="flex items-center justify-between"
            >
              <div className="flex items-center gap-3">
                <div className="relative">
                  <div className="absolute inset-0 bg-cyan-400/20 rounded-xl blur-md" />
                  <div className="relative bg-gradient-to-br from-cyan-400/10 to-blue-500/10 p-2.5 rounded-xl border border-cyan-400/20 backdrop-blur-sm">
                    <Mountain className="w-6 h-6 text-cyan-300 drop-shadow-[0_0_8px_rgba(103,232,249,0.5)]" />
                  </div>
                </div>
                <div className="leading-tight">
                  <h1 className="text-base font-bold text-white drop-shadow-[0_2px_8px_rgba(6,182,212,0.3)]">
                    Snow Monitor
                  </h1>
                  <p className="text-[11px] text-cyan-200/70 font-medium">Avalanche System</p>
                </div>
              </div>

              <button
                onClick={toggleSidebar}
                className="
                  relative group p-2 rounded-lg
                  bg-gradient-to-br from-slate-800/60 to-slate-900/60
                  border border-cyan-400/20
                  hover:border-cyan-400/40
                  backdrop-blur-sm
                  transition-all duration-300
                  shadow-[inset_0_1px_0_rgba(255,255,255,0.05)]
                "
              >
                <div className="absolute inset-0 bg-cyan-400/0 group-hover:bg-cyan-400/10 rounded-lg transition-colors" />
                <X size={16} className="relative text-cyan-200 group-hover:text-white transition-colors" />
              </button>
            </motion.div>
          ) : (
            <div className="flex items-center justify-center">
              <button
                onClick={toggleSidebar}
                className="
                  relative group p-3 rounded-xl
                  bg-gradient-to-br from-cyan-400/10 to-blue-500/10
                  border border-cyan-400/20
                  hover:border-cyan-400/40
                  backdrop-blur-sm
                  transition-all duration-300
                  shadow-[0_4px_16px_rgba(6,182,212,0.15)]
                "
              >
                <div className="absolute inset-0 bg-cyan-400/0 group-hover:bg-cyan-400/10 rounded-xl transition-colors" />
                <Menu size={20} className="relative text-cyan-300 group-hover:text-white transition-colors" />
              </button>
            </div>
          )}
        </div>

        {/* Navigation - ICE CUBES */}
        <nav className="flex-1 overflow-y-auto py-6 px-3 space-y-2 custom-scrollbar">
          <ul className="space-y-2">
            {menuItems.map((item, index) => (
              <motion.li
                key={item.label}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.05 }}
              >
                {item.subItems ? (
                  <div>
                    <button
                      onClick={() => toggleExpand(item.label)}
                      className={`
                        relative w-full flex items-center gap-3 px-4 py-3 rounded-xl
                        transition-all duration-300 group
                        ${!isOpen && 'justify-center px-3'}
                        ${
                          isParentActive(item)
                            ? 'bg-gradient-to-br from-cyan-500/20 to-blue-500/20 border border-cyan-400/30 shadow-[0_4px_16px_rgba(6,182,212,0.2),inset_0_1px_0_rgba(255,255,255,0.1)]'
                            : 'bg-gradient-to-br from-slate-800/40 to-slate-900/40 border border-cyan-400/10 hover:border-cyan-400/30 hover:shadow-[0_4px_16px_rgba(6,182,212,0.15)]'
                        }
                        backdrop-blur-sm
                      `}
                    >
                      {/* Ice shine effect */}
                      <div className="absolute inset-0 bg-gradient-to-br from-white/[0.03] to-transparent rounded-xl pointer-events-none" />
                      
                      <span className={`relative z-10 ${isParentActive(item) ? 'text-cyan-300 drop-shadow-[0_0_8px_rgba(103,232,249,0.6)]' : 'text-cyan-200/70 group-hover:text-cyan-300'} transition-colors`}>
                        {item.icon}
                      </span>

                      <AnimatePresence>
                        {isOpen && (
                          <motion.span
                            initial={{ opacity: 0, width: 0 }}
                            animate={{ opacity: 1, width: 'auto' }}
                            exit={{ opacity: 0, width: 0 }}
                            className={`relative z-10 flex-1 text-left text-sm font-semibold ${
                              isParentActive(item) ? 'text-white' : 'text-slate-200 group-hover:text-white'
                            } transition-colors`}
                          >
                            {item.label}
                          </motion.span>
                        )}
                      </AnimatePresence>

                      {isOpen && (
                        <motion.span
                          animate={{
                            rotate: expandedItems.includes(item.label) ? 180 : 0,
                          }}
                          transition={{ duration: 0.3, ease: 'easeInOut' }}
                          className="relative z-10"
                        >
                          <ChevronDown size={14} className={isParentActive(item) ? 'text-cyan-300' : 'text-slate-400'} />
                        </motion.span>
                      )}
                    </button>

                    {/* Sub-items - smaller ice cubes */}
                    <AnimatePresence>
                      {expandedItems.includes(item.label) && isOpen && (
                        <motion.ul
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          transition={{ duration: 0.3 }}
                          className="ml-3 mt-2 space-y-1.5 overflow-hidden"
                        >
                          {item.subItems.map((subItem) => (
                            <motion.li
                              key={subItem.label}
                              initial={{ x: -10, opacity: 0 }}
                              animate={{ x: 0, opacity: 1 }}
                              transition={{ duration: 0.2 }}
                            >
                              <Link
                                href={subItem.href || '#'}
                                className={`
                                  relative flex items-center gap-3 px-4 py-2.5 rounded-lg
                                  transition-all duration-300 group
                                  ${
                                    isActive(subItem.href || '')
                                      ? 'bg-gradient-to-r from-cyan-500/25 to-blue-500/20 border-l-2 border-cyan-400 shadow-[0_2px_12px_rgba(6,182,212,0.25)]'
                                      : 'bg-slate-800/30 border-l-2 border-transparent hover:border-cyan-400/50 hover:bg-slate-800/50'
                                  }
                                  backdrop-blur-sm
                                `}
                              >
                                <div className="absolute inset-0 bg-gradient-to-br from-white/[0.02] to-transparent rounded-lg pointer-events-none" />
                                
                                <span className={`relative z-10 ${isActive(subItem.href || '') ? 'text-cyan-300' : 'text-cyan-200/60 group-hover:text-cyan-300'} transition-colors`}>
                                  {subItem.icon}
                                </span>
                                <span className={`relative z-10 text-xs font-medium ${isActive(subItem.href || '') ? 'text-white' : 'text-slate-300 group-hover:text-white'} transition-colors`}>
                                  {subItem.label}
                                </span>
                              </Link>
                            </motion.li>
                          ))}
                        </motion.ul>
                      )}
                    </AnimatePresence>
                  </div>
                ) : (
                  <Link
                    href={item.href || '#'}
                    className={`
                      relative flex items-center gap-3 px-4 py-3 rounded-xl
                      transition-all duration-300 group
                      ${!isOpen && 'justify-center px-3'}
                      ${
                        isActive(item.href || '')
                          ? 'bg-gradient-to-br from-cyan-500/20 to-blue-500/20 border border-cyan-400/30 shadow-[0_4px_16px_rgba(6,182,212,0.2),inset_0_1px_0_rgba(255,255,255,0.1)]'
                          : 'bg-gradient-to-br from-slate-800/40 to-slate-900/40 border border-cyan-400/10 hover:border-cyan-400/30 hover:shadow-[0_4px_16px_rgba(6,182,212,0.15)]'
                      }
                      backdrop-blur-sm
                    `}
                  >
                    <div className="absolute inset-0 bg-gradient-to-br from-white/[0.03] to-transparent rounded-xl pointer-events-none" />
                    
                    <span className={`relative z-10 ${isActive(item.href || '') ? 'text-cyan-300 drop-shadow-[0_0_8px_rgba(103,232,249,0.6)]' : 'text-cyan-200/70 group-hover:text-cyan-300'} transition-colors`}>
                      {item.icon}
                    </span>

                    <AnimatePresence>
                      {isOpen && (
                        <motion.span
                          initial={{ opacity: 0, width: 0 }}
                          animate={{ opacity: 1, width: 'auto' }}
                          exit={{ opacity: 0, width: 0 }}
                          className={`relative z-10 text-sm font-semibold ${
                            isActive(item.href || '') ? 'text-white' : 'text-slate-200 group-hover:text-white'
                          } transition-colors`}
                        >
                          {item.label}
                        </motion.span>
                      )}
                    </AnimatePresence>
                  </Link>
                )}
              </motion.li>
            ))}
          </ul>
        </nav>

        {/* Logout + Footer - Frozen bottom */}
        <div className="relative mt-auto p-4 border-t border-cyan-400/10 space-y-3 backdrop-blur-sm">
          <div className="absolute inset-0 bg-gradient-to-t from-slate-950/50 to-transparent pointer-events-none" />
          
          <button
            onClick={handleLogout}
            className={`
              relative w-full flex items-center gap-3 px-4 py-3 rounded-xl
              bg-gradient-to-br from-red-950/30 to-red-900/20
              border border-red-400/20
              hover:border-red-400/40 hover:shadow-[0_4px_16px_rgba(239,68,68,0.2)]
              text-red-200/80 hover:text-red-100
              transition-all duration-300
              backdrop-blur-sm
              ${!isOpen && 'justify-center px-3'}
            `}
          >
            <div className="absolute inset-0 bg-gradient-to-br from-white/[0.02] to-transparent rounded-xl pointer-events-none" />
            <LogOut size={18} className="relative z-10" />
            {isOpen && <span className="relative z-10 text-sm font-semibold">Logout</span>}
          </button>

          <AnimatePresence mode="wait">
            {isOpen ? (
              <motion.div
                key="footer-full"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="text-center text-[11px] text-cyan-200/40 font-medium"
              >
                <p>© 2025 Avalanche Monitoring</p>
                <p className="text-[10px] mt-1 text-cyan-300/30">Ice-Cold Systems</p>
              </motion.div>
            ) : (
              <motion.div
                key="footer-mini"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="text-center text-[11px] text-cyan-200/40"
              >
                <p>©</p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.aside>

      <style jsx global>{`
        .custom-scrollbar::-webkit-scrollbar {
          width: 6px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
          background: rgba(6, 182, 212, 0.05);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
          background: rgba(6, 182, 212, 0.2);
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover {
          background: rgba(6, 182, 212, 0.3);
        }
      `}</style>
    </>
  )
}
