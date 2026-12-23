# backend/risk_v1/slope_calculator.py
"""
Eğim ve bakı (yamaç yönü) hesabı.

Yükseklik önce yerel SRTM dosyalarından (backend/data/*.tif) okunur; nokta
hangi dosyanın içindeyse o kullanılır. Hiçbirinin kapsamında değilse
OpenTopoData servisine sorulur. Yükseklik hiç alınamazsa varsayılan
değer üretilmez: tek nokta için TerrainUnavailableError fırlatılır, toplu
hesapta o noktanın sonucu None olur.
"""

import math
import time
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import requests

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEM_PATH = DATA_DIR / "output_SRTMGL1.tif"   # Bahçesaray çevresi (varsayılan)
API_URL = "https://api.opentopodata.org/v1/srtm30m"
API_MAX_LOCATIONS = 100      # servis sınırı: istek başına 100 konum
API_MIN_INTERVAL = 1.1       # servis sınırı: saniyede 1 istek

OFFSET_DEG = 0.001           # komşu noktaların merkeze uzaklığı (~111 m)
METERS_PER_DEG = 111_000

ASPECT_NAMES = ["Kuzey", "Kuzeydoğu", "Doğu", "Güneydoğu",
                "Güney", "Güneybatı", "Batı", "Kuzeybatı"]

Point = Tuple[float, float]  # (enlem, boylam)


class TerrainUnavailableError(Exception):
    """Nokta için yükseklik verisi alınamadı."""


@lru_cache(maxsize=1)
def _load_dems():
    """data klasöründeki tüm yükseklik dosyaları (ör. Bahçesaray, Bitlis-Dideban)."""
    import rasterio
    dems = []
    paths = sorted(DATA_DIR.glob("*.tif"), key=lambda p: p != DEM_PATH)  # varsayılan önce
    for path in paths:
        try:
            with rasterio.open(path) as ds:
                arr = ds.read(1).astype(np.float64)
                if ds.nodata is not None:
                    arr[arr == ds.nodata] = np.nan
                dems.append((arr, ds.transform))
        except Exception:
            continue
    return dems


def _elevations_from_dem(points: List[Point]) -> List[Optional[float]]:
    """Yerel dosyalardan (bilineer) yükseklik; hiçbir dosyanın kapsamında olmayan noktalar None."""
    from scipy.ndimage import map_coordinates
    out: List[Optional[float]] = [None] * len(points)
    for arr, t in _load_dems():
        todo = [i for i, v in enumerate(out) if v is None]
        if not todo:
            break
        rows = [(points[i][0] - t.f) / t.e - 0.5 for i in todo]
        cols = [(points[i][1] - t.c) / t.a - 0.5 for i in todo]
        values = map_coordinates(arr, [rows, cols], order=1, cval=np.nan)
        for i, v in zip(todo, values):
            if not np.isnan(v):
                out[i] = float(v)
    return out


def _elevations_from_api(points: List[Point]) -> List[Optional[float]]:
    """OpenTopoData'dan yükseklik; alınamayan noktalar None."""
    out: List[Optional[float]] = []
    for start in range(0, len(points), API_MAX_LOCATIONS):
        chunk = points[start:start + API_MAX_LOCATIONS]
        if start:
            time.sleep(API_MIN_INTERVAL)
        locations = "|".join(f"{lat:.6f},{lon:.6f}" for lat, lon in chunk)
        try:
            for attempt in range(3):
                response = requests.get(API_URL, params={"locations": locations}, timeout=30)
                if response.status_code != 429 or attempt == 2:
                    break
                time.sleep(API_MIN_INTERVAL)
            response.raise_for_status()
            out.extend(r["elevation"] for r in response.json()["results"])
        except Exception as e:
            print(f"⚠️ Yükseklik servisi hatası: {e}")
            out.extend([None] * len(chunk))
    return out


def _slope_aspect(lat: float, north: float, south: float, east: float, west: float) -> Dict:
    dy = 2 * OFFSET_DEG * METERS_PER_DEG
    dx = dy * math.cos(math.radians(lat))   # boylam dereceleri kutba doğru kısalır

    dz_dx = (east - west) / dx
    dz_dy = (north - south) / dy

    slope = math.degrees(math.atan(math.hypot(dz_dx, dz_dy)))
    # Bakı = yokuş aşağı yön. 0° kuzey, saat yönünde artar.
    aspect = math.degrees(math.atan2(-dz_dx, -dz_dy)) % 360

    return {
        "slope": round(slope, 2),
        "aspect_degrees": round(aspect, 1),
        "aspect_name": ASPECT_NAMES[int((aspect + 22.5) // 45) % 8],
    }


def get_slope_and_aspect_many(points: List[Point]) -> List[Optional[Dict]]:
    """Birden çok nokta için eğim/bakı. Verisi alınamayan noktanın sonucu None."""
    neighbours = [
        p for lat, lon in points for p in (
            (lat + OFFSET_DEG, lon), (lat - OFFSET_DEG, lon),
            (lat, lon + OFFSET_DEG), (lat, lon - OFFSET_DEG),
        )
    ]
    elevations = _elevations_from_dem(neighbours)

    # Dört komşusundan biri bile eksik olan noktayı tümüyle servisten al:
    # iki kaynağı tek eğim hesabında karıştırma.
    missing = [i for i in range(len(points)) if None in elevations[i * 4:i * 4 + 4]]
    if missing:
        fetched = _elevations_from_api([p for i in missing for p in neighbours[i * 4:i * 4 + 4]])
        for k, i in enumerate(missing):
            elevations[i * 4:i * 4 + 4] = fetched[k * 4:k * 4 + 4]

    results: List[Optional[Dict]] = []
    for i, (lat, _) in enumerate(points):
        e = elevations[i * 4:i * 4 + 4]
        results.append(None if None in e else _slope_aspect(lat, *e))
    return results


def get_slope_and_aspect(lat: float, lon: float) -> Dict:
    """
    Tek nokta için {"slope", "aspect_degrees", "aspect_name"}.
    Yükseklik alınamazsa TerrainUnavailableError fırlatır.
    """
    result = get_slope_and_aspect_many([(lat, lon)])[0]
    if result is None:
        raise TerrainUnavailableError(f"Yükseklik verisi alınamadı: ({lat}, {lon})")
    return result


def get_max_slope_in_area(lat: float, lon: float, radius_km: float = 0.5) -> dict:
    """Merkez çevresinde 5x5 grid tarayıp en dik noktayı bulur."""
    grid_size = 5
    delta = radius_km / 111.0
    step = delta * 2 / (grid_size - 1)
    points = [(lat - delta + i * step, lon - delta + j * step)
              for i in range(grid_size) for j in range(grid_size)]

    results = get_slope_and_aspect_many(points)
    slopes = [{"lat": p[0], "lon": p[1], "slope": r["slope"], "aspect_name": r["aspect_name"]}
              for p, r in zip(points, results) if r]
    if not slopes:
        raise TerrainUnavailableError(f"Yükseklik verisi alınamadı: ({lat}, {lon})")

    steepest = max(slopes, key=lambda s: s["slope"])
    center = results[len(points) // 2]
    return {
        "max_slope": steepest["slope"],
        "max_slope_lat": steepest["lat"],
        "max_slope_lon": steepest["lon"],
        "max_aspect": steepest["aspect_name"],
        "center_slope": center["slope"] if center else None,
        "slope_points": slopes,
        "avg_slope": sum(s["slope"] for s in slopes) / len(slopes),
    }


# Geriye uyumluluk için eski fonksiyon
def get_slope_from_open_elevation(lat: float, lon: float) -> float:
    """Sadece slope döndür"""
    return get_slope_and_aspect(lat, lon)["slope"]
