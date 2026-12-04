"use client"

import React, { useEffect, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { motion } from "framer-motion"
import { Thermometer, Droplets, Wind, Flame, ArrowLeft } from "lucide-react"

import MetricCard from "@/components/MetricCard"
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
  const stationName = searchParams.get("stationName") ?? "Selected Station"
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

  return (
    <div className="min-h-screen flex flex-col bg-[#020617] text-slate-100 text-[12px] md:text-[13px] lg:text-[14px]">
      {/* ÜST BAR (Sidebar yok, sade header) */}
      <header className="px-6 pt-5 pb-4 border-b border-slate-800/70 bg-slate-950/90 backdrop-blur">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500 mb-1">
              Weather Analysis
            </p>
            <h1 className="text-2xl font-semibold text-slate-50 mb-1">
              {stationName}
            </h1>
            <p className="text-xs text-slate-400">
              Meteorological data
              {!isLoading && !error && (
                <>
                  <span className="ml-2 text-[#4FC3F7]">
                    • {metrics.total_records.toLocaleString()} total records
                  </span>
                  <span className="ml-2 text-[#00E676]">
                    • {metrics.data_quality}% quality
                  </span>
                </>
              )}
              {!isLoading && !error && period && (
                <>
                  <span className="ml-2 text-slate-500">
                    • Period: {period.from.slice(0, 10)} – {period.to.slice(0, 10)}
                  </span>
                  <span className="ml-2 text-purple-400">
                    • Source: {useExternalAPI ? "Open-Meteo" : "Station sensors"}
                  </span>
                </>
              )}
            </p>
          </div>

          <button
            onClick={() => router.push("/analytics")}
            className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-xs
                       bg-slate-900/80 border border-slate-700/60
                       hover:bg-slate-800 hover:border-slate-500 transition"
          >
            <ArrowLeft size={14} />
            Back to Station Map
          </button>
        </div>
      </header>

      {/* İÇERİK */}
      <main className="flex-1 overflow-y-auto custom-scrollbar px-10 py-10">
        {isLoading ? (
          <div className="flex items-center justify-center h-64">
            <div className="flex flex-col items-center gap-4">
              <div className="w-12 h-12 border-4 border-cyan-500/30 border-t-cyan-500 rounded-full animate-spin" />
              <p className="text-gray-400">Loading weather data...</p>
            </div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-64 text-gray-400">{error}</div>
        ) : (
          <>
            {/* METRIC CARDS */}
            <motion.div
              initial={{ opacity: 0, y: -12 }}
              animate={{ opacity: 1, y: 0 }}
              className="mb-6"
            >
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <MetricCard
                  title="Average Temperature"
                  value={metrics.avg_temp}
                  unit="°C"
                  icon={Thermometer}
                  gradient="bg-gradient-to-br from-blue-500 to-cyan-500"
                  delay={0}
                  sparklineData={sparklineData}
                />

                <MetricCard
                  title="Average Humidity"
                  value={metrics.avg_humidity}
                  unit="%"
                  icon={Droplets}
                  gradient="bg-gradient-to-br from-blue-600 to-purple-600"
                  delay={0.1}
                  sparklineData={sparklineData}
                />

                <MetricCard
                  title="Average Wind Speed"
                  value={metrics.avg_wind}
                  unit="m/s"
                  icon={Wind}
                  gradient="bg-gradient-to-br from-green-500 to-teal-500"
                  delay={0.2}
                  sparklineData={sparklineData}
                />

                <MetricCard
                  title="Max Temperature"
                  value={metrics.max_temp}
                  unit="°C"
                  icon={Flame}
                  gradient="bg-gradient-to-br from-orange-500 to-red-500"
                  delay={0.3}
                  sparklineData={sparklineData}
                />
              </div>
            </motion.div>

            {/* TEMPERATURE + WIND DIRECTION */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
              <TemperatureChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
              <WindRoseChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
            </div>

            {/* HUMIDITY / PRESSURE / PRECIPITATION */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
              <HumidityChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
              <PressureChart useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />

              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 }}
                className="neu-card p-3 h-28"
              >
                <h3 className="text-xl font-bold mb-4">Precipitation</h3>
                <div className="h-48 flex items-center justify-center text-gray-400">
                  <p>Chart coming soon...</p>
                </div>
              </motion.div>
            </div>

            {/* HISTORICAL DATA TABLE */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
            >
              <DataTable useExternalAPI={useExternalAPI} from={period?.from} to={period?.to} />
            </motion.div>
          </>
        )}
      </main>
    </div>
  )
}