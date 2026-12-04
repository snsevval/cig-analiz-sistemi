import { readFileSync, writeFileSync, existsSync } from "fs"
import { join } from "path"

type CodeEntry = {
  code: string
  expiresAt: number
}

type CodeStore = {
  [email: string]: CodeEntry
}

// Store dosya yolu
const STORE_PATH = join(process.cwd(), "auth-codes.json")

// Store'u dosyadan oku
function loadStore(): CodeStore {
  try {
    if (existsSync(STORE_PATH)) {
      const data = readFileSync(STORE_PATH, "utf-8")
      return JSON.parse(data) as CodeStore
    }
  } catch (err) {
    console.error("Error loading store:", err)
  }
  return {}
}

// Store'u dosyaya yaz
function saveStoreToFile(store: CodeStore) {
  try {
    writeFileSync(STORE_PATH, JSON.stringify(store, null, 2), "utf-8")
  } catch (err) {
    console.error("Error saving store:", err)
  }
}

// Süresi dolmuş kodları temizle
function cleanExpiredCodes(store: CodeStore): CodeStore {
  const now = Date.now()
  const cleaned: CodeStore = {}
  
  for (const [email, entry] of Object.entries(store)) {
    if (entry.expiresAt > now) {
      cleaned[email] = entry
    }
  }
  
  return cleaned
}

// Kod kaydet
export function saveCode(email: string, code: string) {
  const key = email.toLowerCase()
  const expiresAt = Date.now() + 5 * 60 * 1000 // 5 dakika

  // Store'u oku
  let store = loadStore()
  
  // Eski kodları temizle
  store = cleanExpiredCodes(store)
  
  // Yeni kodu ekle
  store[key] = { code, expiresAt }
  
  // Kaydet
  saveStoreToFile(store)

  console.log("💾 ===================================")
  console.log("💾 CODE SAVED TO FILE")
  console.log("💾 Email:", key)
  console.log("💾 Code:", code)
  console.log("💾 Expires at:", new Date(expiresAt).toLocaleString())
  console.log("💾 File:", STORE_PATH)
  console.log("💾 ===================================")
}

// Kod doğrula
export function verifyCode(email: string, code: string): boolean {
  const key = email.toLowerCase()

  // Store'u oku
  let store = loadStore()

  console.log("🔍 ===================================")
  console.log("🔍 VERIFYING CODE")
  console.log("🔍 Email:", key)
  console.log("🔍 Code entered:", code)
  console.log("🔍 File:", STORE_PATH)
  console.log("🔍 Store contents:", Object.keys(store))

  const entry = store[key]

  if (!entry) {
    console.log("❌ No code found for:", key)
    console.log("🔍 ===================================")
    return false
  }

  console.log("✅ Entry found:", entry)

  // Süresi dolmuş mu?
  const now = Date.now()
  if (now > entry.expiresAt) {
    console.log("❌ Code EXPIRED")
    console.log("   Now:", new Date(now).toLocaleString())
    console.log("   Expires:", new Date(entry.expiresAt).toLocaleString())
    
    // Sil
    delete store[key]
    saveStoreToFile(store)
    
    console.log("🔍 ===================================")
    return false
  }

  console.log("✅ Code NOT expired")

  if (entry.code !== code) {
    console.log("❌ Code MISMATCH")
    console.log("   Expected:", entry.code)
    console.log("   Got:", code)
    console.log("🔍 ===================================")
    return false
  }

  console.log("✅ Code MATCH!")

  // Kod doğru → sil
  delete store[key]
  saveStoreToFile(store)
  
  console.log("💾 Code deleted from file")
  console.log("🔍 ===================================")

  return true
}