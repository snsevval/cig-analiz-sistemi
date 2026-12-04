import { NextRequest, NextResponse } from "next/server"
import { saveCode } from "../store"
import { sendVerificationEmail } from "@/lib/email"

export async function POST(req: NextRequest) {
  console.log("🔥 send-code endpoint HIT!")
  
  try {
    const body = await req.json()
    console.log("📦 Request body:", body)

    const { email } = body

    // Validation
    if (!email) {
      console.log("❌ Email missing")
      return NextResponse.json(
        { ok: false, error: "Email gerekli." },
        { status: 400 }
      )
    }

    if (typeof email !== "string") {
      console.log("❌ Email not string:", typeof email)
      return NextResponse.json(
        { ok: false, error: "Email string olmalı." },
        { status: 400 }
      )
    }

    if (!email.includes("@")) {
      console.log("❌ Email invalid:", email)
      return NextResponse.json(
        { ok: false, error: "Geçerli bir e-posta adresi girin." },
        { status: 400 }
      )
    }

    console.log("✅ Email valid:", email)

    // Generate code
    const code = Math.floor(100000 + Math.random() * 900000).toString()
    console.log("🎲 Generated code:", code)

    // Save code to file
    saveCode(email, code)
    console.log("💾 Code saved to store")

    // Send email
    console.log("📧 Attempting to send email...")
    const emailSent = await sendVerificationEmail(email, code)

    if (!emailSent) {
      console.log("❌ Email send failed")
      return NextResponse.json(
        { ok: false, error: "E-posta gönderilemedi. Lütfen tekrar deneyin." },
        { status: 500 }
      )
    }

    console.log("✅ Email sent successfully!")

    return NextResponse.json({ 
      ok: true,
      message: `Doğrulama kodu ${email} adresine gönderildi.`
    })
  } catch (err) {
    console.error("💥 send-code ERROR:", err)
    return NextResponse.json(
      { ok: false, error: "Sunucu hatası." },
      { status: 500 }
    )
  }
}