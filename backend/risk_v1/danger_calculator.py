# backend/risk_v1/danger_calculator.py

import math
import numpy as np
from typing import Dict

def calculate_new_snow(hs_change_24h: float, hs_change_72h: float) -> float:
    """Yeni kar yükleme riski (0-25 puan)"""
    snow24 = min(max(hs_change_24h / 30.0, 0.0), 1.0)
    snow72 = min(max(hs_change_72h / 80.0, 0.0), 1.0)
    return 25.0 * (0.7 * snow24 + 0.3 * snow72)


def calculate_wind_loading(wind_speed: float, wind_direction: float, aspect: float) -> float:
    """Rüzgar yükleme riski (0-20 puan)"""
    wind_to = (wind_direction + 180) % 360
    delta = abs(wind_to - aspect)
    if delta > 180:
        delta = 360 - delta
    
    align = math.cos(math.radians(delta))
    wind_align = (align + 1) / 2.0
    wind_strength = min(wind_speed / 12.0, 1.0)
    
    return 20.0 * wind_strength * wind_align


def calculate_wet_snow(temperature: float, precipitation: float) -> float:
    """Islak kar / yağmur üzerine kar riski (0-10 puan)"""
    temp_factor = 0.0
    if temperature > 0:
        temp_factor = min((temperature - 0) / 5.0, 1.0)
    
    rain_factor = min(precipitation / 10.0, 1.0)
    
    if temperature > 0 and precipitation > 5:
        wet_factor = temp_factor * rain_factor
    else:
        wet_factor = temp_factor * 0.6
    
    return 10.0 * wet_factor


def calculate_stability(sk38: float, stability_class: int, z_sk38: float, 
                       heights: list, hardness: list) -> float:
    """Kar paketi stabilite riski (0-45 puan)"""
    instability_sk = max(0.0, min(1.0 - sk38, 1.0))
    
    cl_factors = {1: 1.25, 2: 1.12, 3: 1.00, 4: 0.92, 5: 0.85}
    cl_factor = cl_factors.get(stability_class, 1.00)
    
    hardness_factor = 1.0
    
    if len(heights) > 0 and len(hardness) > 0 and z_sk38 > 0:
        try:
            wl_index = -1
            min_diff = float('inf')
            for i, h in enumerate(heights):
                diff = abs(h - z_sk38)
                if diff < min_diff:
                    min_diff = diff
                    wl_index = i
            
            if wl_index >= 0 and wl_index < len(hardness):
                h_abs = [abs(h) for h in hardness]
                h_min = min(h_abs)
                h_max = max(h_abs)
                
                if h_max > h_min:
                    h_norm = [(h - h_min) / (h_max - h_min) for h in h_abs]
                    
                    slab_start = max(wl_index - 10, 0)
                    slab_end = wl_index
                    if slab_end > slab_start:
                        slab_h = sum(h_norm[slab_start:slab_end]) / (slab_end - slab_start)
                    else:
                        slab_h = 0
                    
                    weak_start = max(wl_index - 2, 0)
                    weak_end = min(wl_index + 2, len(h_norm))
                    weak_h = sum(h_norm[weak_start:weak_end]) / max(weak_end - weak_start, 1)
                    
                    drop = max(0.0, min(slab_h - weak_h, 1.0))
                    hardness_factor = 1.0 + (0.25 * drop)
                    
                    if z_sk38 > 200:
                        hardness_factor *= 0.9
                        
        except Exception as e:
            print(f"⚠️ Hardness analiz hatası: {e}")
            hardness_factor = 1.0
    
    stab_points = 45.0 * instability_sk * cl_factor * hardness_factor
    return min(stab_points, 45.0)


def get_slope_multiplier(slope: float) -> float:
    """Eğim kapısı"""
    if slope < 25:
        return 0.25
    elif slope < 30:
        return 0.60
    else:
        return 1.00


def calculate_avalanche_danger(
    sk38: float, stability_class: int, z_sk38: float,
    heights: list, hardness: list,
    hs_change_24h: float, hs_change_72h: float,
    temperature: float, wind_speed: float, wind_direction: float,
    precipitation: float, slope: float, aspect: float
) -> dict:
    """Tam çığ tehlike hesaplaması (0-100 puan + 1-5 seviye)"""
    
    slope_mult = get_slope_multiplier(slope)
    
    stab_points = calculate_stability(sk38, stability_class, z_sk38, heights, hardness)
    snow_points = calculate_new_snow(hs_change_24h, hs_change_72h)
    wind_points = calculate_wind_loading(wind_speed, wind_direction, aspect)
    wet_points = calculate_wet_snow(temperature, precipitation)
    
    raw_score = stab_points + snow_points + wind_points + wet_points
    danger_score = min(raw_score * slope_mult, 100.0)
    
    if danger_score >= 81:
        danger_level, level_name = 5, "ÇOK YÜKSEK"
    elif danger_score >= 61:
        danger_level, level_name = 4, "YÜKSEK"
    elif danger_score >= 41:
        danger_level, level_name = 3, "ORTA"
    elif danger_score >= 21:
        danger_level, level_name = 2, "DÜŞÜK"
    else:
        danger_level, level_name = 1, "ÇOK DÜŞÜK"
    
    explanations = []
    if stab_points > 30:
        explanations.append(f"Zayıf kar paketi stabilite (Sk38={sk38:.2f})")
    if snow_points > 15:
        explanations.append(f"Yoğun kar yağışı ({hs_change_24h:.0f}cm/24h)")
    if wind_points > 12:
        explanations.append(f"Güçlü rüzgar yükleme ({wind_speed:.0f} m/s)")
    if wet_points > 5:
        explanations.append(f"Islak kar riski ({temperature:.1f}°C)")
    if slope_mult < 1.0:
        explanations.append(f"Eğim düşük ({slope:.0f}°) - risk azaltıldı")
    
    return {
        "danger_score": round(danger_score, 2),
        "danger_level": danger_level,
        "level_name": level_name,
        "components": {
            "stability": round(stab_points, 2),
            "new_snow": round(snow_points, 2),
            "wind": round(wind_points, 2),
            "wet": round(wet_points, 2),
            "raw_total": round(raw_score, 2),
            "slope_multiplier": slope_mult
        },
        "explanation": " | ".join(explanations) if explanations else "Normal koşullar"
    }