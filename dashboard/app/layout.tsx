import { Inter } from 'next/font/google'
import './globals.css'
import SessionGuard from './SessionGuard'
import Guide from '@/components/guide/Guide'
import 'maplibre-gl/dist/maplibre-gl.css' 

const inter = Inter({ subsets: ['latin', 'latin-ext'], variable: '--font-inter', weight: ['400', '500', '600', '700', '800'] })

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="tr" className={`dark ${inter.variable}`}>
      <head>
        <title>MeteoSens Dashboard</title>
        <link rel="icon" href="/logo.png" type="image/png" />
        <link
          rel="stylesheet"
          href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
        />
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" />
        <script src="https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js" />
      </head>
      <body className={inter.className}>
        <div className="min-h-screen bg-white">
          <main>
            <SessionGuard>{children}</SessionGuard>
          </main>
        </div>
        <Guide />
      </body>
    </html>
  )
}
