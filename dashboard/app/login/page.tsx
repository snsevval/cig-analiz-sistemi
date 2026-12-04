"use client"

import { useState } from "react"
import { useEffect } from "react"
import { useRouter } from "next/navigation"
import { Cloud, Mail, ArrowRight, ShieldCheck, AlertTriangle } from "lucide-react"

export default function LoginPage() {
  const router = useRouter()
  useEffect(() => {
  if (typeof window !== "undefined") {
    localStorage.setItem("meteosens-auth", "ok")
    router.push("/")
  }
}, [])

  const [step, setStep] = useState<"email" | "code">("email")
  const [email, setEmail] = useState("")
  const [code, setCode] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState("")

  // 1. ADIM: MAİLE KOD GÖNDER
  const handleSendCode = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")

    if (!email || !email.includes("@")) {
      setError("Geçerli bir e-posta adresi gir.")
      return
    }

    setIsLoading(true)
    try {
      const res = await fetch("/api/auth/send-code", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      })

      if (!res.ok) {
        const data = await res.json().catch(() => ({}))
        setError(data.error || "Kod gönderilemedi.")
        return
      }

      setStep("code")
    } catch (err) {
      console.error(err)
      setError("Sunucuya ulaşılamadı.")
    } finally {
      setIsLoading(false)
    }
  }

  // 2. ADIM: KODU DOĞRULA
  const handleVerifyCode = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")

    if (!code) {
      setError("Doğrulama kodunu gir.")
      return
    }

    setIsLoading(true)
    try {
      const res = await fetch("/api/auth/verify-code", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, code }),
      })

      const data = await res.json().catch(() => ({}))

      if (!res.ok || !data.ok) {
        setError(data.error || "Kod geçersiz veya süresi dolmuş.")
        return
      }

      // ✅ Başarılı: login flag yaz ve dashboard'a git
      if (typeof window !== "undefined") {
        localStorage.setItem("meteosens-auth", "ok")
      }
      router.push("/")
    } catch (err) {
      console.error(err)
      setError("Sunucuya ulaşılamadı.")
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="min-h-screen w-full bg-[radial-gradient(circle_at_top,_#0f172a,_#020617_65%)] flex items-center justify-center px-4">
      <div className="w-full max-w-xl flex flex-col items-center gap-8">
        {/* Logo + Title */}
        <div className="flex flex-col items-center gap-4">
          <div className="rounded-3xl bg-slate-900/80 border border-slate-800/60 shadow-[0_18px_60px_rgba(0,0,0,0.9)] p-3">
            <div className="rounded-2xl bg-gradient-to-tr from-cyan-400 to-emerald-400 p-3 shadow-lg shadow-emerald-500/40">
              <Cloud className="w-8 h-8 text-slate-950" />
            </div>
          </div>

          <div className="text-center">
            <h1 className="text-3xl font-semibold tracking-tight text-slate-50">
              Avalanche Monitoring
            </h1>
            <p className="mt-1 text-xs uppercase tracking-[0.22em] text-slate-400">
              Secure Access Terminal
            </p>
          </div>
        </div>

        {/* Card */}
        <div className="w-full rounded-3xl bg-slate-900/80 border border-slate-800/80 shadow-[0_24px_80px_rgba(0,0,0,0.95)] backdrop-blur-xl px-8 py-7">
          {/* Card header */}
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-2">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.8)]" />
              <p className="text-sm font-medium text-slate-100">
                System Login
              </p>
            </div>
            <p className="text-[11px] text-slate-500">
              {step === "email" ? "Step 1 / 2" : "Step 2 / 2"}
            </p>
          </div>

          {/* Step text */}
          <p className="text-xs text-slate-400 mb-4">
            {step === "email"
              ? "Enter your e-mail address to receive a one-time verification code."
              : `${email} adresine gönderilen 6 haneli doğrulama kodunu gir.`}
          </p>

          {/* E-posta ekranı */}
          {step === "email" && (
            <form onSubmit={handleSendCode} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-300">
                  Email Address
                </label>
                <div className="relative">
                  <span className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                    <Mail className="w-4 h-4 text-slate-400" />
                  </span>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="admin@meteosens.local"
                    className="w-full rounded-xl bg-slate-950/80 border border-slate-700/80 px-10 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 outline-none focus:border-emerald-400 focus:ring-2 focus:ring-emerald-500/40 transition"
                  />
                </div>
              </div>

              {error && (
                <p className="text-xs text-red-400 bg-red-950/40 border border-red-700/50 rounded-xl px-3 py-2">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={isLoading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-emerald-400 text-slate-950 text-sm font-semibold py-2.5 mt-1 shadow-lg shadow-emerald-500/40 hover:shadow-emerald-400/70 disabled:opacity-60 disabled:cursor-not-allowed transition-transform active:scale-[0.97]"
              >
                {isLoading ? "Sending code…" : "Access System"}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>
          )}

          {/* Kod ekranı */}
          {step === "code" && (
            <form onSubmit={handleVerifyCode} className="space-y-4">
              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-slate-300">
                  6-digit Verification Code
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  value={code}
                  onChange={(e) =>
                    setCode(e.target.value.replace(/\D/g, ""))
                  }
                  className="tracking-[0.45em] text-center text-lg w-full rounded-xl bg-slate-950/80 border border-slate-700/80 px-4 py-2.5 text-slate-100 outline-none focus:border-emerald-400 focus:ring-2 focus:ring-emerald-500/40 transition"
                  placeholder="••••••"
                />
              </div>

              {error && (
                <p className="text-xs text-red-400 bg-red-950/40 border border-red-700/50 rounded-xl px-3 py-2">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={isLoading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-emerald-400 text-slate-950 text-sm font-semibold py-2.5 mt-1 shadow-lg shadow-emerald-500/40 hover:shadow-emerald-400/70 disabled:opacity-60 disabled:cursor-not-allowed transition-transform active:scale-[0.97]"
              >
                Verify & enter dashboard
                <ShieldCheck className="w-4 h-4" />
              </button>

              <button
                type="button"
                className="w-full mt-1.5 text-[11px] text-slate-400 hover:text-emerald-300 transition"
                onClick={() => {
                  setStep("email")
                  setCode("")
                  setError("")
                }}
              >
                E-posta adresini değiştir
              </button>
            </form>
          )}

          {/* Security Notice */}
          <div className="mt-6 rounded-xl border border-amber-500/40 bg-amber-950/20 px-4 py-3 flex gap-3 items-start">
            <div className="mt-0.5">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
            </div>
            <div className="space-y-0.5">
              <p className="text-xs font-semibold text-amber-300">
                Security Notice
              </p>
              <p className="text-[11px] text-amber-100/90 leading-relaxed">
                This terminal provides access to the{" "}
                <span className="font-medium">Avalanche Monitoring Network</span>.
                Unauthorized access is prohibited and all activities are logged
                for safety and audit purposes.
              </p>
            </div>
          </div>

          {/* Footer mini text */}
          <p className="mt-5 text-[10px] text-center text-slate-500">
            Avalanche Monitoring System v2.0 • Görüntü İşleme Tabanlı Çığ
            Analizi ve Sensör Verisi İzleme
          </p>
        </div>
      </div>
    </div>
  )
}
