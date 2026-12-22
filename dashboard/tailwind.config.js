/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // Dark Neumorphism Palette
        // Kırmızı-siyah tema: eski mavi/lacivert renk aileleri kırmızıya ve nötr griye yönlendirildi
        primary: {
          50: '#fef2f2', 100: '#fee2e2', 200: '#fecaca', 300: '#fca5a5', 400: '#f87171',
          500: '#e5232f', 600: '#c8101c', 700: '#a50e18', 800: '#851016', 900: '#6b0f14', 950: '#450a0a',
        },
        cyan: {
          50: '#fef2f2', 100: '#fee2e2', 200: '#fecaca', 300: '#fca5a5', 400: '#f87171',
          500: '#e5232f', 600: '#c8101c', 700: '#a50e18', 800: '#851016', 900: '#6b0f14', 950: '#450a0a',
        },
        blue: {
          50: '#fef2f2', 100: '#fee2e2', 200: '#fecaca', 300: '#fca5a5', 400: '#f87171',
          500: '#e5232f', 600: '#c8101c', 700: '#a50e18', 800: '#851016', 900: '#6b0f14', 950: '#450a0a',
        },
        sky: {
          50: '#fef2f2', 100: '#fee2e2', 200: '#fecaca', 300: '#fca5a5', 400: '#f87171',
          500: '#e5232f', 600: '#c8101c', 700: '#a50e18', 800: '#851016', 900: '#6b0f14', 950: '#450a0a',
        },
        indigo: {
          50: '#fef2f2', 100: '#fee2e2', 200: '#fecaca', 300: '#fca5a5', 400: '#f87171',
          500: '#e5232f', 600: '#c8101c', 700: '#a50e18', 800: '#851016', 900: '#6b0f14', 950: '#450a0a',
        },
        slate: {
          50: '#fafafa', 100: '#f4f4f5', 200: '#e4e4e7', 300: '#d4d4d8', 400: '#a1a1aa',
          500: '#71717a', 600: '#52525b', 700: '#3f3f46', 800: '#27272a', 900: '#18181b', 950: '#09090b',
        },
        dark: {
          50: '#2e2e33', 100: '#26262a', 200: '#1f1f23', 300: '#19191c', 400: '#141416',
          500: '#0f0f11', 600: '#0b0b0d', 700: '#070708', 800: '#030304', 900: '#000000',
        },
        accent: {
          blue: '#e5232f',
          purple: '#8b5cf6',
          pink: '#ec4899',
          orange: '#f59e0b',
          green: '#10b981',
          red: '#ef4444',
        }
      },
      boxShadow: {
        'neu-sm': '3px 3px 6px #0a0e13, -3px -3px 6px #1a1f2e',
        'neu-md': '6px 6px 12px #0a0e13, -6px -6px 12px #1a1f2e',
        'neu-lg': '10px 10px 20px #0a0e13, -10px -10px 20px #1a1f2e',
        'neu-inset': 'inset 3px 3px 6px #0a0e13, inset -3px -3px 6px #1a1f2e',
        'neu-hover': '8px 8px 16px #0a0e13, -8px -8px 16px #1e2533',
        // Light mode
        'neu-light-sm': '3px 3px 6px #d1d5db, -3px -3px 6px #ffffff',
        'neu-light-md': '6px 6px 12px #d1d5db, -6px -6px 12px #ffffff',
        'neu-light-lg': '10px 10px 20px #d1d5db, -10px -10px 20px #ffffff',
        'neu-light-inset': 'inset 3px 3px 6px #d1d5db, inset -3px -3px 6px #ffffff',
      },
      animation: {
        'fade-in': 'fadeIn 0.5s ease-in-out',
        'slide-in': 'slideIn 0.3s ease-out',
        'slide-up': 'slideUp 0.3s ease-out',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
        'float': 'float 3s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideIn: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(0)' },
        },
        slideUp: {
          '0%': { transform: 'translateY(20px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        pulseGlow: {
          '0%, 100%': { opacity: '1', boxShadow: '0 0 20px rgba(59, 130, 246, 0.5)' },
          '50%': { opacity: '0.8', boxShadow: '0 0 30px rgba(59, 130, 246, 0.8)' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-10px)' },
        },
      },
      backdropBlur: {
        xs: '2px',
      },
    },
  },
  plugins: [],
}

