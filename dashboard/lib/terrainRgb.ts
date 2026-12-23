// MapTiler terrain-rgb karolarından yükseklik / eğim / bakı okuma.
// Yükseklik = -10000 + (R*65536 + G*256 + B) * 0.1  (metre)

const ZOOM = 11 // 512 px karo, ~30 m/piksel (Türkiye enlemlerinde)
const TILE = 512

type Tile = { x: number; y: number; data: Uint8ClampedArray }

export type Sampler = {
  elevation: (lat: number, lon: number) => number
  slopeAspect: (lat: number, lon: number) => { slope: number; aspect: number }
}

const lonToX = (lon: number, z: number) => ((lon + 180) / 360) * 2 ** z
const latToY = (lat: number, z: number) => {
  const r = (lat * Math.PI) / 180
  return ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z
}

async function loadTile(x: number, y: number, key: string): Promise<Tile> {
  const url = `https://api.maptiler.com/tiles/terrain-rgb-v2/${ZOOM}/${x}/${y}.webp?key=${key}`
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Arazi karosu alınamadı (${res.status})`)
  const bmp = await createImageBitmap(await res.blob())
  const canvas = document.createElement('canvas')
  canvas.width = TILE
  canvas.height = TILE
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!
  ctx.drawImage(bmp, 0, 0, TILE, TILE)
  return { x, y, data: ctx.getImageData(0, 0, TILE, TILE).data }
}

/** Verilen kutuyu kapsayan karoları indirir ve örnekleyici döndürür. */
export async function loadTerrain(
  south: number, west: number, north: number, east: number,
): Promise<Sampler> {
  const key = process.env.NEXT_PUBLIC_MAPTILER_KEY
  if (!key) throw new Error('NEXT_PUBLIC_MAPTILER_KEY tanımlı değil')

  // eğim hesabındaki komşu örnekler için biraz pay bırak
  const pad = 0.01
  const x0 = Math.floor(lonToX(west - pad, ZOOM)), x1 = Math.floor(lonToX(east + pad, ZOOM))
  const y0 = Math.floor(latToY(north + pad, ZOOM)), y1 = Math.floor(latToY(south - pad, ZOOM))

  const jobs: Promise<Tile>[] = []
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) jobs.push(loadTile(x, y, key))
  const tiles = new Map<string, Tile>()
  for (const t of await Promise.all(jobs)) tiles.set(`${t.x}/${t.y}`, t)

  const px = (gx: number, gy: number) => {
    const t = tiles.get(`${Math.floor(gx / TILE)}/${Math.floor(gy / TILE)}`)
    if (!t) return NaN
    const i = ((gy % TILE) * TILE + (gx % TILE)) * 4
    const d = t.data
    return -10000 + (d[i] * 65536 + d[i + 1] * 256 + d[i + 2]) * 0.1
  }

  const elevation = (lat: number, lon: number) => {
    const fx = lonToX(lon, ZOOM) * TILE - 0.5
    const fy = latToY(lat, ZOOM) * TILE - 0.5
    const ix = Math.floor(fx), iy = Math.floor(fy)
    const ax = fx - ix, ay = fy - iy
    const a = px(ix, iy), b = px(ix + 1, iy), c = px(ix, iy + 1), d = px(ix + 1, iy + 1)
    return (a * (1 - ax) + b * ax) * (1 - ay) + (c * (1 - ax) + d * ax) * ay
  }

  const slopeAspect = (lat: number, lon: number) => slopeFrom(elevation, lat, lon)

  return { elevation, slopeAspect }
}

/** Merkezî farklarla eğim (°) ve bakı (°, kuzeyden saat yönünde, yamacın baktığı yön). */
export function slopeFrom(
  elev: (lat: number, lon: number) => number | null,
  lat: number, lon: number, dM = 45,
): { slope: number; aspect: number } {
  const dLat = dM / 111320
  const dLon = dM / (111320 * Math.cos((lat * Math.PI) / 180))
  const e = elev(lat, lon + dLon), w = elev(lat, lon - dLon)
  const n = elev(lat + dLat, lon), s = elev(lat - dLat, lon)
  if ([e, w, n, s].some(v => v == null || !isFinite(v as number))) return { slope: NaN, aspect: NaN }
  const dzdx = ((e as number) - (w as number)) / (2 * dM)
  const dzdy = ((n as number) - (s as number)) / (2 * dM)
  const slope = (Math.atan(Math.hypot(dzdx, dzdy)) * 180) / Math.PI
  const aspect = ((Math.atan2(-dzdx, -dzdy) * 180) / Math.PI + 360) % 360
  return { slope, aspect }
}

const DIRS = ['K', 'KD', 'D', 'GD', 'G', 'GB', 'B', 'KB']
export const aspectName = (deg: number) => (isFinite(deg) ? DIRS[Math.round(deg / 45) % 8] : '—')
