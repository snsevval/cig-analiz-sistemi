# risk_v2.py (calibrated for avalanche peak on very low Sk38)
from __future__ import annotations
import math
from typing import Optional, Dict, Tuple
import numpy as np
import pandas as pd
from risk_v1.pro_parser import add_packed_layers_to_df

# ---------------------------
# Calibration toggles / thresholds
# ---------------------------
USE_STABILITY_CLASS_MULT = False      # CL güvenilmez → kapat
MISSING_SK38_DEFAULT = 0.45           # Sk38 yoksa nötr-orta
SK38_INVALID_HIGH = 900.0             # sentinel (NA)
SK38_BAD = 0.20                       # <=0.20 ciddi instabil
SK38_GOOD = 0.80                      # >=0.80 daha stabil

# Bu: "Sk38 gerçekten çığ öncesi alarm seviyesine düştüyse"
# final riski biraz yukarı taşı (tarih yok, tamamen fizik tabanlı)
SK38_CRITICAL = 0.15                  # niViz'te 0.10 / 0.14 gördün
AVALANCHE_BOOST_MAX = 1.20            # max +20% (kontrollü)

# ---------------------------
# Helpers
# ---------------------------
def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))

def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 1.0 if x >= edge1 else 0.0
    t = clamp01((x - edge0) / (edge1 - edge0))
    return t * t * (3.0 - 2.0 * t)

def exp_squash(raw01: float, k: float = 2.6) -> float:
    raw01 = clamp01(raw01)
    return 1.0 - math.exp(-k * raw01)

def deg2rad(deg: float) -> float:
    return (deg % 360.0) * math.pi / 180.0

def unit_vector_from_bearing_deg(bearing_deg: float) -> Tuple[float, float]:
    th = deg2rad(bearing_deg)
    return (math.sin(th), math.cos(th))

def dot2(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + 0.0

# ---------------------------
# Terrain (0..1)
# ---------------------------
def terrain_score(slope_deg: float) -> float:
    up = smoothstep(25.0, 32.0, slope_deg)
    down = 1.0 - smoothstep(47.0, 55.0, slope_deg)
    return clamp01(up * down)

# ---------------------------
# Meteo Loading & Trigger (0..1)
# ---------------------------
def loading_snow_score(hs24_cm: float, hs72_cm: Optional[float] = None) -> float:
    s24 = smoothstep(3.0, 25.0, hs24_cm)
    if hs72_cm is None or (isinstance(hs72_cm, float) and math.isnan(hs72_cm)):
        return clamp01(s24)
    s72 = smoothstep(8.0, 70.0, hs72_cm)
    return clamp01(0.65 * s24 + 0.35 * s72)

def wind_slab_score_vector(wind_dir_from_deg: float, wind_speed_ms: float, aspect_deg: float, hs24_cm: float) -> float:
    wind_to_deg = (wind_dir_from_deg + 180.0) % 360.0
    w = unit_vector_from_bearing_deg(wind_to_deg)
    a = unit_vector_from_bearing_deg(aspect_deg)

    align_dot = dot2(w, a)              # [-1, 1]
    align01 = (align_dot + 1.0) / 2.0   # [0, 1]
    align_star = 0.15 + 0.85 * align01

    speed = smoothstep(4.0, 12.0, wind_speed_ms)
    new_snow = smoothstep(1.0, 20.0, hs24_cm)
    snow_factor = 0.30 + 0.70 * new_snow

    return clamp01(speed * align_star * snow_factor)

def warming_rain_score(temp_now_c: float, temp_change_24h_c: float, precip_24h_mm: float) -> float:
    wetness = smoothstep(-4.0, 1.5, temp_now_c)
    warming = smoothstep(1.5, 7.0, temp_change_24h_c)
    rain = smoothstep(1.0, 10.0, precip_24h_mm) * smoothstep(-0.5, 1.0, temp_now_c)
    return clamp01(0.45 * wetness + 0.25 * warming + 0.30 * rain)

def meteo_trigger_score(
    hs24_cm: float,
    hs72_cm: Optional[float],
    wind_speed_ms: float,
    wind_dir_from_deg: float,
    aspect_deg: float,
    temp_now_c: float,
    temp_change_24h_c: float,
    precip_24h_mm: float = 0.0,
) -> Dict[str, float]:
    L = loading_snow_score(hs24_cm, hs72_cm)
    W = wind_slab_score_vector(wind_dir_from_deg, wind_speed_ms, aspect_deg, hs24_cm)
    H = warming_rain_score(temp_now_c, temp_change_24h_c, precip_24h_mm)

    synergy = 1.0 + 0.25 * (L * W)
    M = clamp01((0.45 * L + 0.30 * W + 0.25 * H) * synergy)

    return {
        "meteo": M,
        "loading_snow": L,
        "wind_slab": W,
        "warming_rain": H,
        "synergy": synergy,
        "precip_24h_mm": float(precip_24h_mm),
    }

# ---------------------------
# Snowpack Instability from Sk38 (0..1)
# ---------------------------
def class_multiplier(cl: Optional[str]) -> float:
    if not USE_STABILITY_CLASS_MULT:
        return 1.0
    if cl is None:
        return 1.0
    c = str(cl).strip().lower()
    if c in ("0", "-1", "nan", ""):
        return 1.0
    if "poor" in c:
        return 1.10
    if "fair" in c:
        return 1.00
    if "good" in c:
        return 0.92
    return 1.0

def instability_from_index_log(idx: float, bad: float, good: float) -> float:
    idx = float(idx)
    bad = max(float(bad), 1e-6)
    good = max(float(good), bad + 1e-6)
    idx = max(idx, 1e-6)

    logi = math.log10(idx)
    log_bad = math.log10(bad)
    log_good = math.log10(good)

    # 0 at bad, 1 at good
    t = smoothstep(log_bad, log_good, logi)
    # invert so small idx => high instability
    return clamp01(1.0 - t)

def snowpack_instability(
    sk38: float,
    z_sk38_cm: Optional[float],
    stability_class: Optional[str],
    sn38: Optional[float] = None,
    z_sn38_cm: Optional[float] = None,
    sdef: Optional[float] = None,
    z_sdef_cm: Optional[float] = None,
    treat_zero_as_missing: bool = True
) -> Dict[str, float]:

    def is_missing(v: Optional[float]) -> bool:
        if v is None:
            return True
        try:
            fv = float(v)
        except Exception:
            return True
        if math.isnan(fv):
            return True
        if fv >= SK38_INVALID_HIGH:  # 900 sentinel
            return True
        if fv < 0.0:
            return True
        if treat_zero_as_missing and fv == 0.0:
            return True
        return False

    if is_missing(sk38):
        return {
            "snowpack": MISSING_SK38_DEFAULT,
            "instab_sk": MISSING_SK38_DEFAULT,
            "depth_factor": 1.0,
            "class_mult": class_multiplier(stability_class),
            "base": MISSING_SK38_DEFAULT,
            "extra": 0.0,
            "missing_sk38": 1.0,
        }

    instab_sk = instability_from_index_log(float(sk38), bad=SK38_BAD, good=SK38_GOOD)

    if is_missing(z_sk38_cm):
        depth_factor = 1.0
    else:
        d = 1.0 - smoothstep(60.0, 140.0, float(z_sk38_cm))
        depth_factor = clamp01(0.60 + 0.40 * d)

    base = clamp01(instab_sk * depth_factor * class_multiplier(stability_class))

    extra = 0.0
    if not is_missing(sn38):
        instab_sn = instability_from_index_log(float(sn38), bad=0.20, good=1.00)
        if not is_missing(z_sn38_cm):
            d = 1.0 - smoothstep(60.0, 160.0, float(z_sn38_cm))
            instab_sn *= clamp01(0.65 + 0.35 * d)
        extra += 0.20 * instab_sn

    if not is_missing(sdef):
        instab_sd = instability_from_index_log(float(sdef), bad=0.30, good=1.20)
        if not is_missing(z_sdef_cm):
            d = 1.0 - smoothstep(60.0, 160.0, float(z_sdef_cm))
            instab_sd *= clamp01(0.65 + 0.35 * d)
        extra += 0.10 * instab_sd

    S = clamp01(0.80 * base + extra)

    return {
        "snowpack": S,
        "instab_sk": instab_sk,
        "depth_factor": depth_factor,
        "class_mult": class_multiplier(stability_class),
        "base": base,
        "extra": extra,
        "missing_sk38": 0.0,
    }

# ---------------------------
# FINAL v2 per-row
# ---------------------------
def risk_level_from_score(score_0_100: float) -> str:
    if score_0_100 < 20:
        return "Low"
    if score_0_100 < 40:
        return "Moderate"
    if score_0_100 < 60:
        return "Considerable"
    if score_0_100 < 80:
        return "High"
    return "Very High"

def compute_risk_v2_row(
    slope: float,
    aspect_deg: float,
    temperature: float,
    wind_speed: float,
    wind_direction: float,
    hs_change_24h: float,
    temp_change_24h: float,
    sk38: float,
    z_sk38: Optional[float],
    stability_class: Optional[str],
    hs_change_72h: Optional[float] = None,
    sn38: Optional[float] = None,
    z_sn38: Optional[float] = None,
    sdef: Optional[float] = None,
    z_sdef: Optional[float] = None,
    precip_24h_mm: float = 0.0,
    slab_present: bool = True,
) -> Dict[str, float | str]:

    T = terrain_score(float(slope))

    sp = snowpack_instability(
        sk38=sk38,
        z_sk38_cm=z_sk38,
        stability_class=stability_class,
        sn38=sn38,
        z_sn38_cm=z_sn38,
        sdef=sdef,
        z_sdef_cm=z_sdef,
        treat_zero_as_missing=True,
    )
    S = float(sp["snowpack"])

    mt = meteo_trigger_score(
        hs24_cm=float(hs_change_24h),
        hs72_cm=hs_change_72h,
        wind_speed_ms=float(wind_speed),
        wind_dir_from_deg=float(wind_direction),
        aspect_deg=float(aspect_deg),
        temp_now_c=float(temperature),
        temp_change_24h_c=float(temp_change_24h),
        precip_24h_mm=float(precip_24h_mm),
    )
    M = float(mt["meteo"])

    # ============================================================================
    # SLAB MULTIPLIER
    # ============================================================================
    slab_multiplier = 1.0
    if not slab_present:
        slab_multiplier = 0.25
        S = S * slab_multiplier

    # Snowpack (Sk38) dominant: for slab avalanches this should drive the peak
    core = clamp01(0.70 * S + 0.30 * M)

    raw = clamp01(T * core)

    # Avalanche boost: only if Sk38 is truly critical (<=0.15-ish)
    boost = 1.0
    try:
        if float(sk38) <= SK38_CRITICAL:
            b = smoothstep(SK38_CRITICAL, 0.05, float(sk38))
            boost = 1.0 + (AVALANCHE_BOOST_MAX - 1.0) * b
    except Exception:
        boost = 1.0

    raw_boosted = clamp01(raw * boost)

    score01 = exp_squash(raw_boosted, k=2.8)
    score100 = 100.0 * score01
    level = risk_level_from_score(score100)

    return {
        "S_snowpack_instability": round(S, 5),
        "M_meteo_trigger": round(M, 5),
        "T_terrain_score": round(T, 5),
        "raw_core": round(raw, 5),
        "raw_boosted": round(raw_boosted, 5),
        "risk_score_v2_0_100": round(score100, 2),
        "risk_level_v2": level,

        "instab_sk": round(float(sp["instab_sk"]), 5),
        "depth_factor": round(float(sp["depth_factor"]), 5),
        "missing_sk38": float(sp["missing_sk38"]),
        "loading_snow": round(float(mt["loading_snow"]), 5),
        "wind_slab": round(float(mt["wind_slab"]), 5),
        "warming_rain": round(float(mt["warming_rain"]), 5),
        "precip_24h_mm": round(float(mt["precip_24h_mm"]), 3),
        "synergy": round(float(mt["synergy"]), 5),
        "boost": round(float(boost), 5),
        "slab_multiplier": round(slab_multiplier, 3),
    }

# ---------------------------
# Apply to a dataframe
# ---------------------------
def add_risk_v2_columns(df: pd.DataFrame, pro_df: pd.DataFrame = None) -> pd.DataFrame:
    """
    pro_df: PRO DataFrame (opsiyonel, slab detection için)
    """
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce")
    out = out.sort_values("timestamp")

    out["temp_change_24h_c"] = out["temperature"] - out["temperature"].shift(24)

    if "hs_change_72h" not in out.columns:
        out["hs_change_72h"] = out["hs_cm"] - out["hs_cm"].shift(72)

    if "precip_24h_mm" not in out.columns:
        out["precip_24h_mm"] = np.nan

    if "precip_mm" in out.columns:
        if out["precip_24h_mm"].isna().all():
            out["precip_24h_mm"] = out["precip_mm"].rolling(24, min_periods=1).sum()

    # ============================================================================
    # SLAB DETECTION ENTEGRASYONU
    # ============================================================================
    slab_info = {}
    if pro_df is not None and not pro_df.empty and 'slab_present' in pro_df.columns:
        pro_indexed = pro_df.set_index('timestamp')

        for ts in out['timestamp']:
            if ts in pro_indexed.index:
                slab_info[ts] = bool(pro_indexed.loc[ts, 'slab_present'])
            else:
                slab_info[ts] = True

    # ============================================================================
    # TEK BİR LOOP - TÜM PARAMETRELER + SLAB_PRESENT
    # ============================================================================
    results = []
    for _, r in out.iterrows():
        ts = r['timestamp']
        slab_present = slab_info.get(ts, True)

        res = compute_risk_v2_row(
            slope=r["slope"],
            aspect_deg=r["aspect_degrees"],
            temperature=r["temperature"],
            wind_speed=r["wind_speed"],
            wind_direction=r["wind_direction"],
            hs_change_24h=r["hs_change_24h"],
            temp_change_24h=r["temp_change_24h_c"] if pd.notna(r["temp_change_24h_c"]) else 0.0,
            sk38=r["Sk38"],
            z_sk38=r["z_Sk38"] if "z_Sk38" in out.columns else None,
            stability_class=r["stability_class"],
            hs_change_72h=r["hs_change_72h"] if pd.notna(r.get("hs_change_72h", np.nan)) else None,
            sn38=r["Sn38"] if "Sn38" in out.columns else None,
            z_sn38=r["z_Sn38"] if "z_Sn38" in out.columns else None,
            sdef=r["Sdef"] if "Sdef" in out.columns else None,
            z_sdef=r["z_Sdef"] if "z_Sdef" in out.columns else None,
            precip_24h_mm=r["precip_24h_mm"] if pd.notna(r.get("precip_24h_mm", np.nan)) else 0.0,
            slab_present=slab_present,
        )
        results.append(res)

    res_df = pd.DataFrame(results, index=out.index)
    out = pd.concat([out, res_df], axis=1)

    if pro_df is not None and not pro_df.empty and 'layers' in pro_df.columns:
        # PRO'dan layers kolonunu merge et
        pro_layers = pro_df[['timestamp', 'layers']].copy()
        out = out.merge(pro_layers, on='timestamp', how='left')

        # Packed layers hesapla
        out = add_packed_layers_to_df(out, target_cm=3.0)

    return out

if __name__ == "__main__":
    pass