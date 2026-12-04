// Servis adresleri. Sunucuda (Docker) derleme sırasında göreli yol verilir, yerelde varsayılanlar geçerlidir.
export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5001'
export const TERRAIN_URL = process.env.NEXT_PUBLIC_TERRAIN_URL || 'http://127.0.0.1:8010'
