"""
risk_v4.py — Çığ risk algoritması V4 ("dengeli", testte M3 adıyla sınandı)

30 Türkiye çığı (1992–2026) üzerinde test edilen algoritma. Meteorolojik
tetikleyicileri literatür eşikleriyle ölçer ve fırtınadan sonra soğuk sürdükçe
tehlikeyi hemen düşürmez:

  yük   = yeni kar: son 72 saatte ≥30 cm veya son 24 saatte ≥20 cm
          (+1 °C altı yağış kar sayılır, 1 mm ≈ 1 cm). Yük hafızası: fırtına yükü
          her saat azalır; yarı ömür −10 °C ve altında 96 saat, 0 °C ve üstünde 24 saat.
  rüzgâr= son 48 saatte 12+ saat ≥7 m/s rüzgâr (taşınacak taze kar varsa)
  yağmur= son 48 saatte ≥10 mm kar üstü yağmur
  ısınma= soğuk dönemden sonra 48 saatte ≥30 °C·saat pozitif sıcaklık
  risk  = 100 × [1 − (1−0.9·yük)(1−0.7·rüzgâr)(1−0.8·yağmur)(1−0.6·ısınma)] × (kar örtüsü ≥20 cm)

Kalıcı zayıf katman (insan tetiklemesine açık durum) ayrı bir uyarıdır ve risk
skoruna katılmaz: zayıf katman × SNOWPACK SK38 < 1 × son 14 günde soğuk dönem.

Test sonucu (ERA5 girdisiyle): çığ anında ≥80 olan çığ 14/30, çığdan 0–2 gün önce
dahil 16/30; tipik 40 günlük pencerede ortanca 4 kritik gün. Ayrıntı:
reports/Türkiye çığ olayları örüntü analizi.md
"""
from typing import Optional

import numpy as np
import pandas as pd

LAPSE_RATE = 0.0065  # °C / m


def _sig(x, thr: float, k: float):
    return 1.0 / (1.0 + np.exp(-(np.asarray(x, dtype=float) - thr) / k))


def _persist(temp_c: np.ndarray, load: np.ndarray) -> np.ndarray:
    """s(t) = max(yük(t), s(t-1)·r(T)); soğukta yük yavaş, ılıkta hızlı azalır."""
    out = np.empty_like(load)
    s = 0.0
    for i in range(len(load)):
        t = temp_c[i]
        if np.isnan(t):
            h = 48.0
        elif t <= -10:
            h = 96.0
        elif t >= 0:
            h = 24.0
        else:
            h = 24.0 + (-t) / 10.0 * 72.0
        s = max(load[i], s * 0.5 ** (1.0 / h))
        out[i] = s
    return out


def risk_level(score: float) -> str:
    if score >= 80:
        return "Very High"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Moderate"
    if score >= 20:
        return "Low"
    return "Very Low"


def add_risk_v4_columns(df: pd.DataFrame, temp_offset_c: float = 0.0) -> pd.DataFrame:
    """
    Saatlik DataFrame'e V4 risk kolonlarını ekler. Ekran ve rapor değişmeden çalışsın diye
    sonuç `risk_score_v3_0_100` / `risk_level_v3` kolonlarına da yazılır; eski V3 skoru
    `risk_score_v3_old` olarak saklanır.

    Gerekli kolonlar: timestamp, temperature (°C), precip_mm (mm/saat), wind_speed (m/s), hs_cm.
    İsteğe bağlı: Sk38, has_weak (V3 S hesabından).
    temp_offset_c: yükseklik düzeltmesi (hava verisinin ızgara yüksekliği ile nokta yüksekliği farkı).
    """
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce")
    out = out.sort_values("timestamp").reset_index(drop=True)

    T = pd.to_numeric(out.get("temperature"), errors="coerce") + float(temp_offset_c)
    P = pd.to_numeric(out.get("precip_mm"), errors="coerce").fillna(0.0).clip(lower=0)
    W = pd.to_numeric(out.get("wind_speed"), errors="coerce").fillna(0.0)
    HS = pd.to_numeric(out.get("hs_cm"), errors="coerce").fillna(0.0)

    snow_cm = P.where(T <= 1.0, 0.0)            # 1 mm su ≈ 1 cm yeni kar
    rain_mm = P.where(T > 1.0, 0.0)
    hn24 = snow_cm.rolling(24, min_periods=1).sum()
    hn72 = snow_cm.rolling(72, min_periods=1).sum()
    hn120 = snow_cm.rolling(120, min_periods=1).sum()
    rain48 = rain_mm.rolling(48, min_periods=1).sum()
    wind7_48 = (W >= 7.0).astype(float).rolling(48, min_periods=1).sum()
    pdh48 = T.clip(lower=0).fillna(0).rolling(48, min_periods=1).sum()
    tmin_prev72 = T.shift(24).rolling(72, min_periods=1).min().fillna(T)
    cold14 = (T < -15).astype(float).rolling(24 * 14, min_periods=1).sum() / 24.0

    load_now = 1 - (1 - _sig(hn72, 30, 6)) * (1 - _sig(hn24, 20, 4))
    load = _persist(T.to_numpy(dtype=float), np.asarray(load_now, dtype=float))
    avail = np.clip(hn120.to_numpy() / 10.0, 0, 1)
    wind = _sig(wind7_48, 12, 3) * avail
    rain = _sig(rain48, 10, 3)
    warm = _sig(pdh48, 30, 8) * _sig(-tmin_prev72, 5, 2)
    trigger = 1 - (1 - 0.9 * load) * (1 - 0.7 * wind) * (1 - 0.8 * rain) * (1 - 0.6 * warm)
    snow_on_ground = _sig(HS, 20, 5)
    score = 100.0 * trigger * snow_on_ground

    # Kalıcı zayıf katman uyarısı (skora katılmaz)
    sk38 = pd.to_numeric(out.get("Sk38"), errors="coerce") if "Sk38" in out else pd.Series(np.nan, index=out.index)
    sk_unstable = (1 / (1 + np.exp((sk38.where(sk38 < 900) - 1.0) / 0.15))).fillna(0.0)
    has_weak = out["has_weak"].fillna(False).astype(float) if "has_weak" in out else 0.0
    persistent = has_weak * sk_unstable * _sig(cold14, 1.0, 0.4) * _sig(HS, 25, 5)

    if "risk_score_v3_0_100" in out:
        out["risk_score_v3_old"] = out["risk_score_v3_0_100"]
    out["hn24_cm"] = hn24.round(1)
    out["hn72_cm"] = hn72.round(1)
    out["rain48_mm"] = rain48.round(1)
    out["loading_snow_v3"] = np.round(load, 3)
    out["wind_slab_v3"] = np.round(wind, 3)
    out["warming_rain_v3"] = np.round(np.maximum(rain, warm), 3)
    out["rapid_loading_v3"] = np.round(_sig(hn24, 20, 4), 3)
    out["M_meteo_trigger_v3"] = np.round(trigger, 3)
    out["M_effective_v3"] = out["M_meteo_trigger_v3"]
    out["core_SM"] = np.round(score / 100.0, 3)
    out["risk_score_v3_0_100"] = np.round(score, 2)
    out["risk_level_v3"] = [risk_level(s) for s in score]
    out["persistent_weak_v4"] = np.round(persistent, 3)
    out["persistent_weak_warning"] = persistent >= 0.5
    out["risk_algorithm"] = "v4"
    return out


def temperature_offset(point_elevation_m: Optional[float], grid_elevation_m: Optional[float]) -> float:
    """Hava verisinin ızgara yüksekliğinden noktanın yüksekliğine sıcaklık düzeltmesi (°C)."""
    try:
        if point_elevation_m is None or grid_elevation_m is None:
            return 0.0
        return -LAPSE_RATE * (float(point_elevation_m) - float(grid_elevation_m))
    except (TypeError, ValueError):
        return 0.0
