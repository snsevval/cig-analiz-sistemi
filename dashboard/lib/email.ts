import nodemailer from "nodemailer"

// Email transporter oluştur
const transporter = nodemailer.createTransport({
  service: process.env.EMAIL_SERVICE || "gmail",
  host: process.env.EMAIL_HOST || "smtp.gmail.com",
  port: parseInt(process.env.EMAIL_PORT || "587"),
  secure: false, // true for 465, false for other ports
  auth: {
    user: process.env.EMAIL_FROM,
    pass: process.env.EMAIL_PASSWORD,
  },
})

// Email gönderme fonksiyonu
export async function sendVerificationEmail(
  toEmail: string,
  code: string
): Promise<boolean> {
  try {
    console.log("📧 Sending email to:", toEmail)
    console.log("📧 Code:", code)
    console.log("📧 From:", process.env.EMAIL_FROM)

    const info = await transporter.sendMail({
      from: `"Cig Analiz" <${process.env.EMAIL_FROM}>`,
      to: toEmail,
      subject: "Çığ Analiz - Doğrulama Kodu",
      html: `
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="UTF-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #f3f4f6;">
          <div style="max-width: 600px; margin: 40px auto; background: white; border-radius: 16px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); overflow: hidden;">
            
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #06b6d4 0%, #10b981 100%); padding: 32px; text-align: center;">
              <div style="display: inline-block; background: white; border-radius: 16px; padding: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);">
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#06b6d4" stroke-width="2">
                  <path d="M3 15c0 1.657 4.03 3 9 3s9-1.343 9-3"></path>
                  <path d="M3 9c0 1.657 4.03 3 9 3s9-1.343 9-3"></path>
                  <ellipse cx="12" cy="9" rx="9" ry="3"></ellipse>
                  <path d="M3 9v6"></path>
                  <path d="M21 9v6"></path>
                </svg>
              </div>
              <h1 style="color: white; margin: 16px 0 0 0; font-size: 28px; font-weight: 700;">MeteoSens</h1>
              <p style="color: rgba(255,255,255,0.9); margin: 8px 0 0 0; font-size: 14px;">Meteoroloji İzleme Sistemi</p>
            </div>

            <!-- Body -->
            <div style="padding: 40px 32px;">
              <h2 style="color: #1f2937; margin: 0 0 16px 0; font-size: 24px; font-weight: 600;">Doğrulama Kodu</h2>
              <p style="color: #6b7280; margin: 0 0 24px 0; font-size: 16px; line-height: 1.6;">
                Giriş yapmak için aşağıdaki 6 haneli kodu kullanın:
              </p>

              <!-- Code Box -->
              <div style="background: linear-gradient(135deg, #f0fdfa 0%, #ecfdf5 100%); border: 2px solid #10b981; border-radius: 12px; padding: 24px; text-align: center; margin: 24px 0;">
                <div style="font-size: 36px; font-weight: 700; letter-spacing: 8px; color: #047857; font-family: 'Courier New', monospace;">
                  ${code}
                </div>
              </div>

              <p style="color: #6b7280; margin: 24px 0 0 0; font-size: 14px; line-height: 1.6;">
                ⏱️ Bu kod <strong>5 dakika</strong> geçerlidir.
              </p>

              <div style="background: #fef3c7; border-left: 4px solid #f59e0b; padding: 16px; margin: 24px 0; border-radius: 8px;">
                <p style="color: #92400e; margin: 0; font-size: 14px;">
                  ⚠️ <strong>Güvenlik Uyarısı:</strong> Bu kodu kimseyle paylaşmayın.
                </p>
              </div>
            </div>

            <!-- Footer -->
            <div style="background: #f9fafb; padding: 24px 32px; border-top: 1px solid #e5e7eb; text-align: center;">
              <p style="color: #9ca3af; margin: 0; font-size: 12px;">
                Bu e-posta MeteoSens sistemi tarafından otomatik olarak gönderilmiştir.
              </p>
              <p style="color: #9ca3af; margin: 8px 0 0 0; font-size: 12px;">
                © 2025 MeteoSens - TÜBİTAK 2209-A
              </p>
            </div>

          </div>
        </body>
        </html>
      `,
      text: `
MeteoSens - Doğrulama Kodu

Dashboard'a giriş yapmak için aşağıdaki kodu kullanın:

${code}

Bu kod 5 dakika geçerlidir.

Güvenlik Uyarısı: Bu kodu kimseyle paylaşmayın.

© 2025 MeteoSens - TÜBİTAK 2209-A
      `,
    })

    console.log("✅ Email sent successfully!")
    console.log("📧 Message ID:", info.messageId)
    return true
  } catch (error) {
    console.error("❌ Email send error:", error)
    return false
  }
}

// Transporter'ı test et
export async function testEmailConnection(): Promise<boolean> {
  try {
    await transporter.verify()
    console.log("✅ Email server ready")
    return true
  } catch (error) {
    console.error("❌ Email server error:", error)
    return false
  }
}