import { NextRequest, NextResponse } from "next/server"
import { verifyCode } from "../store"

export async function POST(req: NextRequest) {
  console.log("🔥 verify-code endpoint HIT!")
  
  try {
    const body = await req.json()
    console.log("📦 Request body:", body)

    const { email, code } = body

    // Validation
    if (!email || typeof email !== "string" || !email.includes("@")) {
      console.log("❌ Invalid email:", email)
      return NextResponse.json(
        { ok: false, error: "Geçerli email gerekli." },
        { status: 400 }
      )
    }

    if (!code || typeof code !== "string") {
      console.log("❌ Invalid code:", code)
      return NextResponse.json(
        { ok: false, error: "Kod gerekli." },
        { status: 400 }
      )
    }

    console.log("🔍 Verifying code for:", email)
    console.log("🔍 Code entered:", code)

    const ok = verifyCode(email, code)

    if (!ok) {
      console.log("❌ Code verification FAILED")
      return NextResponse.json(
        { ok: false, error: "Kod geçersiz veya süresi dolmuş." },
        { status: 400 }
      )
    }

    console.log("✅ Code verification SUCCESS")
    return NextResponse.json({ ok: true })
  } catch (err) {
    console.error("💥 verify-code ERROR:", err)
    return NextResponse.json(
      { ok: false, error: "Sunucu hatası." },
      { status: 500 }
    )
  }
}