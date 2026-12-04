"use client"

import { useEffect } from "react"
import { usePathname, useRouter } from "next/navigation"

export default function SessionGuard({
  children,
}: {
  children: React.ReactNode
}) {
  const router = useRouter()
  const pathname = usePathname()

  useEffect(() => {
    // sadece client tarafında çalışsın
    if (typeof window === "undefined") return

    // /login sayfasında kontrol etme, serbest olsun
    if (pathname.startsWith("/login")) return

    const ok = localStorage.getItem("meteosens-auth")

    // session yoksa login'e at
    if (!ok) {
      router.push("/login")
    }
  }, [pathname, router])

  return <>{children}</>
}
