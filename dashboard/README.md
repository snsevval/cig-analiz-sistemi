# 🌡️ MeteoSens Dashboard

Modern, responsive meteorological monitoring dashboard with Dark Neumorphism design.

## ✨ Features

- 🎨 **Dark Neumorphism Design** - Modern 3D soft shadow design
- 🌓 **Dark/Light Mode** - Toggle between themes
- 📱 **Fully Responsive** - Mobile, tablet, desktop optimized
- 🎭 **Smooth Animations** - Framer Motion powered
- 📊 **Interactive Charts** - Real-time data visualization
- 🔔 **Notifications** - Real-time alerts
- 🎯 **Connection Status** - Live monitoring indicator
- 🗂️ **Collapsible Sidebar** - With sub-menus

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd dashboard
npm install
```

### 2. Run Development Server

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000)

### 3. Build for Production

```bash
npm run build
npm start
```

## 📂 Project Structure

```
dashboard/
├── app/
│   ├── globals.css          # Global styles & Neumorphism
│   ├── layout.tsx            # Root layout
│   └── page.tsx              # Dashboard page
├── components/
│   ├── Sidebar.tsx           # Navigation sidebar
│   ├── Header.tsx            # Top header with search
│   └── MetricCard.tsx        # Metric display cards
├── contexts/
│   └── ThemeContext.tsx      # Theme management
├── public/                   # Static assets
├── tailwind.config.js        # Tailwind configuration
├── tsconfig.json             # TypeScript config
└── package.json              # Dependencies
```

## 🎨 Design System

### Colors

**Dark Mode (Default)**
- Background: `#0f1419` (dark-500)
- Surface: `#1a1f2e` (dark-300)
- Primary: `#3b82f6` (blue-600)
- Accent: `#8b5cf6` (purple-600)

**Light Mode**
- Background: `#f8fafc` (gray-50)
- Surface: `#ffffff`
- Primary: `#0284c7` (blue-600)

### Neumorphic Shadows

```css
/* Dark Mode */
shadow-neu-sm: 3px 3px 6px #0a0e13, -3px -3px 6px #1a1f2e
shadow-neu-md: 6px 6px 12px #0a0e13, -6px -6px 12px #1a1f2e
shadow-neu-lg: 10px 10px 20px #0a0e13, -10px -10px 20px #1a1f2e

/* Light Mode */
shadow-neu-light-sm: 3px 3px 6px #d1d5db, -3px -3px 6px #ffffff
```

## 🔌 Backend Integration (Coming Next)

The dashboard will connect to FastAPI backend:

```typescript
// lib/api.ts
const API_BASE = 'http://localhost:5001'

export const fetchMetrics = async () => {
  const res = await fetch(`${API_BASE}/api/metrics`)
  return res.json()
}
```

## 📊 Components

### MetricCard

```tsx
<MetricCard
  title="Average Temperature"
  value={12.5}
  unit="°C"
  icon={Thermometer}
  trend={{ value: 2.5, isPositive: true }}
  gradient="bg-gradient-to-br from-blue-500 to-cyan-500"
  sparklineData={[...]}
/>
```

### Sidebar

```tsx
<Sidebar 
  isOpen={true} 
  toggleSidebar={() => setOpen(!open)} 
/>
```

### Header

```tsx
<Header
  toggleSidebar={() => {}}
  connectionStatus="connected"
  lastUpdate={new Date()}
/>
```

## 🎯 Upcoming Features

- [ ] Recharts integration
- [ ] Temperature time series chart
- [ ] Wind rose polar chart
- [ ] Precipitation donut chart
- [ ] Depth sensors heatmap
- [ ] SHM comparison dual-line chart
- [ ] Data table with export
- [ ] Real-time WebSocket updates
- [ ] Alert configuration
- [ ] User settings

## 🛠️ Tech Stack

- **Framework:** Next.js 14
- **Language:** TypeScript
- **Styling:** Tailwind CSS
- **Animations:** Framer Motion
- **Icons:** Lucide React
- **Charts:** Recharts (coming)
- **State:** React Query (coming)

## 📱 Responsive Breakpoints

- **Mobile:** < 768px (sidebar overlay)
- **Tablet:** 768px - 1024px (sidebar toggleable)
- **Desktop:** > 1024px (sidebar expanded)

## 🎨 Theme Toggle

Press the Sun/Moon icon in header to switch themes.
Preference saved in localStorage.

## 🔥 Performance

- Client-side rendering for interactivity
- Framer Motion for smooth 60fps animations
- Lazy loading for charts
- Optimized Tailwind CSS (purge unused)


## 🤝 Contributing

This is a Tübitak research project.

---

Made with ❤️ by Şevval
