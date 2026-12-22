"use client"

import React, { useEffect, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { RED, sans, MountainArt, PageHeader, RedThemeStyles } from "@/components/theme/RedTheme"
import DataTable from "@/components/DataTable"
import TemperatureChart from "@/components/TemperatureChart"
import HumidityChart from "@/components/HumidityChart"
import PressureChart from "@/components/PressureChart"
import WindRoseChart from "@/components/WindRoseChart"
import { fetchLatestTimestamp, fetchMetrics, fetchTimeSeries } from "@/lib/api"
import { openMeteoApi } from "@/lib/openMeteoApi"

// Veritabanındaki sensör kayıtlarının ait olduğu istasyon (Atatürk Üniversitesi)
const SENSOR_STATION_ID = "2"

const daysBefore = (day: string, n: number) => {
  const d = new Date(`${day}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() - n)
  return d.toISOString().slice(0, 10)
}

interface WeatherMetrics {
  avg_temp: number
  avg_humidity: number
  avg_wind: number
  max_temp: number
  total_records: number
  data_quality: number
}

export default function WeatherAnalysisPage() {
  const router = useRouter()
  const searchParams = useSearchParams()

  // Station Analytics sayfasından gelen parametreler
  const stationName = searchParams.get("stationName") ?? "Seçili İstasyon"
  const from = searchParams.get("from")
  const to = searchParams.get("to")
  const station = searchParams.get("station")
  const lat = searchParams.get("selectedLat") ?? searchParams.get("lat")
  const lon = searchParams.get("selectedLon") ?? searchParams.get("lon")

  // Verinin gerçekte geldiği kaynak: sensör ya da Open-Meteo
  const [useExternalAPI, setUseExternalAPI] = useState(false)
  const [period, setPeriod] = useState<{ from: string; to: string } | null>(null)
  const [error, setError] = useState<string | null>(null)

  const [metrics, setMetrics] = useState<WeatherMetrics>({
    avg_temp: 0,
    avg_humidity: 0,
    avg_wind: 0,
    max_temp: 0,
    total_records: 0,
    data_quality: 100,
  })

  const [isLoading, setIsLoading] = useState(true)
  const [sparklineData, setSparklineData] = useState<number[]>([])

  useEffect(() => {
    // Sensör kaydı varsa yükler; yoksa false döner
    const loadSensor = async () => {
      let start = from, end = to
      if (!start || !end) {
        const latest = await fetchLatestTimestamp()
        if (!latest) return false
        end = latest.slice(0, 10)
        start = daysBefore(end, 6)
      }
      const range = { from: `${start} 00:00:00`, to: `${end} 23:59:59` }
      const m = await fetchMetrics(range.from, range.to)
      if (!m.valid_records) return false

      const temps = await fetchTimeSeries("temperature", range.from, range.to, 10000, true)
      setMetrics(m)
      setSparklineData(temps.slice(-20).map((t) => t.value))
      setPeriod(range)
      setUseExternalAPI(false)
      return true
    }

    // Seçilen konumun Open-Meteo verisi; grafikler session storage'dan okur
    const loadOpenMeteo = async () => {
      if (!lat || !lon || !from || !to) throw new Error("Konum veya tarih seçilmedi")
      const data = await openMeteoApi.getWeatherData({
        latitude: parseFloat(lat), longitude: parseFloat(lon), startDate: from, endDate: to,
      })
      sessionStorage.setItem("externalAPIData", JSON.stringify({ source: "open-meteo", data }))

      const valid = (values: (number | null)[]) => values.filter((v): v is number => v !== null)
      const avg = (values: number[]) => values.reduce((a, b) => a + b, 0) / values.length
      const temps = valid(data.hourly.temperature_2m)
      if (temps.length === 0) throw new Error("Bu tarih aralığı için veri yok")

      setMetrics({
        avg_temp: avg(temps),
        avg_humidity: avg(valid(data.hourly.relative_humidity_2m)),
        avg_wind: avg(valid(data.hourly.wind_speed_10m)),
        max_temp: Math.max(...temps),
        total_records: temps.length,
        data_quality: Math.round((temps.length / data.hourly.temperature_2m.length) * 100),
      })
      setSparklineData(temps.slice(-20))
      setPeriod({ from, to })
      setUseExternalAPI(true)
    }

    const loadData = async () => {
      setIsLoading(true)
      setError(null)
      try {
        const isSensorStation = !station || station === SENSOR_STATION_ID
        // Sensöre ulaşılamazsa da Open-Meteo denenir
        const loaded = isSensorStation && (await loadSensor().catch(() => false))
        if (!loaded) await loadOpenMeteo()
      } catch (err) {
        console.error("Hava durumu verisi yüklenemedi:", err)
        setError(err instanceof Error ? err.message : "Veri yüklenemedi")
      }
      setIsLoading(false)
    }

    loadData()
  }, [station, lat, lon, from, to])

  const slope = searchParams.get("slope")
  const aspect = searchParams.get("aspect")
  const coords = lat && lon ? `${Number(lat).toFixed(4)}°K · ${Number(lon).toFixed(4)}°D` : ""
  const shownPeriod = period ? `${period.from.slice(0, 10)} → ${period.to.slice(0, 10)}` : from && to ? `${from} → ${to}` : ""
  const cards = [
    { label: "Ortalama Sıcaklık", value: metrics.avg_temp, unit: "°C" },
    { label: "Ortalama Nem", value: metrics.avg_humidity, unit: "%" },
    { label: "Ortalama Rüzgâr Hızı", value: metrics.avg_wind, unit: "m/s" },
    { label: "Maksimum Sıcaklık", value: metrics.max_temp, unit: "°C" },
  ]

  return (
    <div className="red-theme" style={{ minHeight: "100vh", background: RED.bg, color: RED.text, fontFamily: sans, position: "relative", overflowX: "hidden" }}>
      <RedThemeStyles />
      <main style={{ position: "relative", zIndex: 1, maxWidth: 1280, margin: "0 auto", padding: "32px 24px 40px" }}>
        {isLoading ? (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16, padding: "80px 0" }}>
            <div style={{ width: 44, height: 44, border: "4px solid rgba(229,35,47,0.25)", borderTopColor: RED.red, borderRadius: "50%", animation: "red-spin 0.8s linear infinite" }} />
            <p style={{ color: RED.dim, margin: 0 }}>Hava durumu verisi yükleniyor…</p>
          </div>
        ) : error ? (
          <div style={{ textAlign: "center", padding: "80px 0", color: RED.dim }}>{error}</div>
        ) : (
          <>
            {/* Üst kısım: solda kaynak ve özet değerler, sağda konum ve tarih aralığı */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 32, marginBottom: 30 }}>
            <div>
            <p style={{ margin: "0 0 10px", fontSize: 12, color: RED.dim }}>
              Kaynak: <b style={{ color: RED.text, fontWeight: 600 }}>{useExternalAPI ? "Open-Meteo" : "İstasyon sensörleri"}</b>
              <span style={{ margin: "0 8px", color: RED.faint }}>·</span>
              {metrics.total_records.toLocaleString("tr-TR")} kayıt
              <span style={{ margin: "0 8px", color: RED.faint }}>·</span>
              %{metrics.data_quality} veri bütünlüğü
            </p>

            <div style={{ display: "flex", flexWrap: "wrap", gap: "14px 44px", margin: "6px 0 0" }}>
              {cards.map(c => (
                <div key={c.label}>
                  <p style={{ margin: 0, fontSize: 12, color: RED.dim }}>{c.label}</p>
                  <p style={{ margin: "2px 0 0", fontSize: 26, fontWeight: 700, color: RED.text, lineHeight: 1.2 }}>
                    {Number(c.value).toFixed(1)} <span style={{ fontSize: 14, fontWeight: 400, color: RED.dim }}>{c.unit}</span>
                  </p>
                </div>
              ))}
            </div>
            </div>

            <div style={{ textAlign: "right", flexShrink: 0 }}>
              {stationName && <p style={{ margin: 0, fontSize: 15, fontWeight: 700, color: RED.text }}>{stationName}</p>}
              {coords && <p style={{ margin: "4px 0 0", fontSize: 14, fontWeight: 600, color: RED.text }}>{coords.replace(" · ", ", ")}</p>}
              {shownPeriod && <p style={{ margin: "2px 0 0", fontSize: 14, color: RED.dim }}>{shownPeriod}</p>}
              <MountainArt width={300} style={{ marginLeft: "auto", marginTop: 6, opacity: 0.85 }} />
            </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 0.85fr)", gap: 40, marginBottom: 36 }}>
              <TemperatureChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
              <WindRoseChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: 40, marginBottom: 36 }}>
              <HumidityChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
              <PressureChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
            </div>

            <DataTable useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
          </>
        )}
      </main>

      <style>{`
        /* kartlar kutusuz; yalnız ipucu balonları kart görünümünde */
        .red-theme .neu-card { background: #ffffff !important; border: 1px solid ${RED.border} !important;
          border-radius: 10px !important; box-shadow: 0 6px 20px rgba(17,17,20,0.10) !important; }
        .red-theme .neu-card.p-6 { background: transparent !important; border: none !important; box-shadow: none !important; padding: 0 !important; }
        .red-theme .neu-card h2, .red-theme .neu-card h3 { font-size: 16px !important; font-weight: 600 !important; color: ${RED.text} !important; }
        .red-theme .neu-card .mb-6, .red-theme .neu-card .mb-4 { margin-bottom: 10px !important; }
        .red-theme .neu-card .h-80 { height: 15rem !important; }
        .red-theme .neu-card .h-64 { height: 12rem !important; }
        .red-theme .neu-card .text-sm { font-size: 12.5px !important; }
        .red-theme .gradient-text { background: none !important; -webkit-text-fill-color: ${RED.text} !important; }
        .red-theme .neu-button, .red-theme .neu-input { background: #ffffff !important; border: 1px solid ${RED.borderStrong} !important;
          color: ${RED.text} !important; box-shadow: none !important; }
        .red-theme .bg-primary-500\\/20, .red-theme .bg-purple-500\\/20 { background: ${RED.redSoft} !important; border-color: ${RED.red} !important; }
        .red-theme .text-primary-400, .red-theme .text-purple-400 { color: #c8101c !important; }
        .red-theme .text-gray-300, .red-theme .text-gray-200 { color: ${RED.text} !important; }
        .red-theme .text-gray-400 { color: ${RED.dim} !important; }
        .red-theme .border-dark-200 { border-color: ${RED.border} !important; }
        .red-theme .hover\\:bg-dark-200:hover { background: rgba(229,35,47,0.05) !important; }
        .red-theme .skeleton { background: rgba(17,17,20,0.06) !important; }
        /* grafik eksenleri açık zemine göre */
        .red-theme .recharts-cartesian-axis-tick-value, .red-theme .recharts-cartesian-axis-tick-value tspan { fill: ${RED.dim} !important; }
        .red-theme .recharts-label, .red-theme .recharts-label tspan { fill: ${RED.dim} !important; }
        .red-theme .recharts-cartesian-axis-line, .red-theme .recharts-cartesian-axis-tick-line { stroke: rgba(17,17,20,0.25) !important; }
        .red-theme .recharts-cartesian-grid line { stroke: rgba(17,17,20,0.08) !important; }
        .red-theme .recharts-legend-item-text { color: ${RED.text} !important; }
      `}</style>
    </div>
  )
}
