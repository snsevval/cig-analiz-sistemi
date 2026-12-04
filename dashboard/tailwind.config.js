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
        primary: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          200: '#bae6fd',
          300: '#7dd3fc',
          400: '#38bdf8',
          500: '#0ea5e9',
          600: '#0284c7',
          700: '#0369a1',
          800: '#075985',
          900: '#0c4a6e',
        },
        dark: {
          50: '#2d3748',
          100: '#252d3d',
          200: '#1e2533',
          300: '#1a1f2e',
          400: '#151924',
          500: '#0f1419',
          600: '#0a0e13',
          700: '#06080c',
          800: '#030406',
          900: '#000000',
        },
        accent: {
          blue: '#3b82f6',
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

