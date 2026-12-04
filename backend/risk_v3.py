# risk_v3.py
"""
Risk V3.1: Component-based avalanche risk assessment

🆕 V3.1 UPGRADES (Çığ verilerinden kalibre edildi):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. RAPID LOADING × TEMPERATURE FACTOR:
   • Hızlı kar yükleme (3h/6h) × Sıcaklık faktörü
   • Islak kar (>-2°C) → Hızlı yükleme ÇOK etkili (ağır → ezer)
   • Kuru kar (<-5°C) → Hızlı yükleme AZ etkili (hafif → stabilize olur)

2. WARMING WEIGHT INCREASED:
   • w_warm: 0.45 → 0.60 ✅
   • Islak kar riski artırıldı (5 Şubat çığından öğrenildi)

3. NEW SYNERGY:
   • Warming + Rapid Loading kombinasyonu ekstra tehlikeli!

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
GERÇEK ÇIĞ VERİLERİNDEN ÖĞRENDIKLERIMIZ:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

4 Şubat 2020 (ÇIĞ OLDU):
  • Hızlı yükleme: 19.7 cm / 3h ⚡
  • Sıcaklık: -2.4°C (orta)
  → Orta sert kar → Hızlı yükleme etkili → ÇIĞ ✅

5 Şubat 2020 (ÇIĞ OLDU):
  • Yavaş yükleme: 3.2 cm / 3h
  • Sıcaklık: -0.3°C (çok sıcak!)
  • Warming: 0.849 (çok yüksek!)
  → Islak kar → Ağır → Weak layer eziliyor → ÇIĞ ✅

13 Ocak 2020 (ÇIĞ OLMADI):
  • ÇOK hızlı yükleme: 26.5 cm / 3h ⚡⚡⚡
  • Sıcaklık: -5.9°C (soğuk)
  → Kuru kar (powder) → Hafif → Yavaş sıkışır → Stabilizasyon şansı → ÇIĞ YOK ❌

8 Şubat 2020 (ÇIĞ OLMADI):
  • Hızlı yükleme: 24.7 cm / 3h ⚡⚡
  • Sıcaklık: -4.1°C (soğuk)
  → Kuru kar → Stabilizasyon → ÇIĞ YOK ❌

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

COMPONENTS:
- S: Snowpack instability (weak+slab detection)
- M: Meteo trigger (loading, wind, warming, rapid loading × temperature)
- R: Final risk (conditional on weak+slab presence)
"""

import numpy as np
import pandas as pd
import ast
import json
from typing import List, Dict, Any, Optional
from risk_v1.pro_parser import extract_weak_and_slab_package



# ============================================================================
# FRONTEND-INSPIRED HELPER FUNCTIONS
# ============================================================================

def normalize_grain_type(grain_type):
    """
    Frontend'teki normalizeGrainType() fonksiyonunun Python versiyonu
    Grain type'ı kategorize et: PP, DF, RG, FC, DH, SH, MFCR, IF, OTHER
    """
    if grain_type is None or pd.isna(grain_type):
        return 'OTHER'
    
    # String ise
    if isinstance(grain_type, str):
        s = grain_type.strip().upper()
        
        if s.startswith('PP'):
            return 'PP'
        if s.startswith('DF'):
            return 'DF'
        if s.startswith('RG'):
            return 'RG'
        if 'FC' in s:
            return 'FC'
        if 'DH' in s:
            return 'DH'
        if 'SH' in s:
            return 'SH'
        if ('MF' in s and 'CR' in s) or 'MFCR' in s:
            return 'MFCR'
        if s.startswith('IF'):
            return 'IF'
        
        # Sayıya çevirmeyi dene
        try:
            n = int(s)
        except:
            return 'OTHER'
    else:
        # Sayı ise
        try:
            n = int(grain_type)
        except:
            return 'OTHER'
    
    # İlk digit'e göre kategorize et
    first_digit = n // 100
    
    if first_digit == 1:
        return 'PP'
    elif first_digit == 2:
        return 'DF'
    elif first_digit == 3:
        return 'RG'
    elif first_digit == 4:
        return 'FC'
    elif first_digit == 5:
        return 'DH'
    elif first_digit == 6:
        return 'SH'
    elif first_digit == 7:
        return 'MFCR'
    elif first_digit == 8:
        return 'IF'
    else:
        return 'OTHER'


def get_hardness_opacity(hardness):
    """
    Frontend'teki getHardnessOpacity() fonksiyonunun Python versiyonu
    Hardness değerine göre opacity hesapla (soft/hard göstergesi)
    
    Args:
        hardness: float veya None
    
    Returns:
        float: opacity [0.25-1.0]
            - 0.25-0.45: çok yumuşak (weak)
            - 0.45-0.70: orta
            - 0.70-1.00: sert (strong)
    """
    if hardness is None or pd.isna(hardness):
        return 0.45
    
    try:
        h = float(hardness)
    except:
        return 0.45
    
    if not np.isfinite(h):
        return 0.45
    
    # Negatif hardness (Snowpack hand hardness scale: -6 to 0)
    if h < 0:
        clamped = max(-6, min(-1, h))
        t = (clamped - (-1)) / (-6 - (-1))  # -1 → 0, -6 → 1
        op = 0.35 + t * (1.0 - 0.35)
        return max(0.25, min(1.0, op))
    
    # Pozitif hardness (0 to 5)
    clamped = max(0, min(5, h))
    t = clamped / 5.0
    op = 0.35 + t * (1.0 - 0.35)
    return max(0.25, min(1.0, op))


def pack_adjacent_layers(layers: List[Dict]) -> List[Dict]:
    """
    Frontend'teki packAdjacentLayers() fonksiyonunun Python versiyonu
    Aynı grain type'a sahip komşu layer'ları birleştir
    
    Args:
        layers: Raw layer listesi
    
    Returns:
        List[Dict]: Paketlenmiş layer'lar
            Her packed layer:
            - grain_key: normalize edilmiş grain tipi
            - z_bot_cm, z_top_cm: alt ve üst sınır
            - thickness_cm: toplam kalınlık
            - hardness_avg: ortalama hardness
            - density_avg: ortalama density
    """
    # Geçerli layer'ları filtrele ve sırala
    safe = []
    for l in layers:
        if not isinstance(l, dict):
            continue
        
        z_bot = l.get('z_bot_cm')
        z_top = l.get('z_top_cm')
        
        if z_bot is None or z_top is None:
            continue
        
        try:
            z_bot = float(z_bot)
            z_top = float(z_top)
            
            if np.isfinite(z_bot) and np.isfinite(z_top):
                safe.append(l)
        except:
            continue
    
    if not safe:
        return []
    
    # z_bot'a göre sırala
    safe.sort(key=lambda x: float(x['z_bot_cm']))
    
    packs = []
    cur = None
    hard_sum = 0.0
    hard_n = 0
    dens_sum = 0.0
    dens_n = 0
    
    def flush():
        nonlocal cur, hard_sum, hard_n, dens_sum, dens_n, packs
        
        if cur is None:
            return
        
        cur['hardness_avg'] = hard_sum / hard_n if hard_n > 0 else None
        cur['density_avg'] = dens_sum / dens_n if dens_n > 0 else None
        packs.append(cur)
    
    for l in safe:
        grain_key = normalize_grain_type(l.get('grain_type'))
        z_bot = float(l['z_bot_cm'])
        z_top = float(l['z_top_cm'])
        
        thickness = l.get('thickness_cm')
        if thickness is None:
            thickness = z_top - z_bot
        else:
            thickness = float(thickness)
        
        # Hardness ve density
        h = l.get('hardness')
        d = l.get('density_kg_m3')
        
        try:
            h = float(h) if h is not None and np.isfinite(float(h)) else None
        except:
            h = None
        
        try:
            d = float(d) if d is not None and np.isfinite(float(d)) else None
        except:
            d = None
        
        # İlk layer
        if cur is None:
            cur = {
                'grain_key': grain_key,
                'grain_type_repr': l.get('grain_type'),
                'z_bot_cm': z_bot,
                'z_top_cm': z_top,
                'thickness_cm': max(0, thickness),
                'hardness_avg': None,
                'density_avg': None,
            }
            hard_sum = h if h is not None else 0.0
            hard_n = 1 if h is not None else 0
            dens_sum = d if d is not None else 0.0
            dens_n = 1 if d is not None else 0
            continue
        
        # Aynı grain type → birleştir
        if cur['grain_key'] == grain_key:
            cur['z_top_cm'] = z_top
            cur['thickness_cm'] += max(0, thickness)
            
            if h is not None:
                hard_sum += h
                hard_n += 1
            
            if d is not None:
                dens_sum += d
                dens_n += 1
        else:
            # Farklı grain type → flush ve yeni başla
            flush()
            
            cur = {
                'grain_key': grain_key,
                'grain_type_repr': l.get('grain_type'),
                'z_bot_cm': z_bot,
                'z_top_cm': z_top,
                'thickness_cm': max(0, thickness),
                'hardness_avg': None,
                'density_avg': None,
            }
            hard_sum = h if h is not None else 0.0
            hard_n = 1 if h is not None else 0
            dens_sum = d if d is not None else 0.0
            dens_n = 1 if d is not None else 0
    
    # Son layer'ı flush et
    flush()
    
    return packs


# ============================================================================
# UTILS
# ============================================================================

def parse_layers(val):
    """
    Layer listesi parse et - değişik veri tiplerine karşı güvenli
    
    Args:
        val: DataFrame hücresinden gelen değer (list, None, numpy array, vb.)
    
    Returns:
        List[Dict]: Parse edilmiş layer listesi
    """
    # 1. None check
    if val is None:
        return []
    
    # 2. NaN check (scalar için)
    try:
        if pd.isna(val):
            return []
    except (ValueError, TypeError):
        # pd.isna array için patlarsa, devam et
        pass
    
    # 3. Boş liste check
    if isinstance(val, list) and len(val) == 0:
        return []
    
    # 4. String check (bazen JSON string olabilir)
    if isinstance(val, str):
        import json
        try:
            val = json.loads(val)
        except:
            return []
    
    # 5. Liste değilse boş dön
    if not isinstance(val, (list, tuple)):
        return []
    
    # 6. Liste elemanları dict mi kontrol et
    layers = []
    for item in val:
        if isinstance(item, dict):
            layers.append(item)
    
    return layers


def sigmoid(x):
    """Standard sigmoid."""
    x = np.clip(x, -20, 20)
    return 1 / (1 + np.exp(-x))


def sigmoid_shifted(x, thr: float, k: float):
    """
    Shifted sigmoid: eşik altı → 0
    
    Args:
        x: input value
        thr: threshold (x < thr → output ≈ 0)
        k: steepness
    
    Returns:
        0..1 sigmoid centered at thr
    """
    return sigmoid(k * (x - thr))


# ============================================================================
# S: SNOWPACK INSTABILITY (V4 - FRONTEND LOGIC)
# ============================================================================

def _clamp01(x: float) -> float:
    return float(np.clip(x, 0.0, 1.0))

def _sigmoid(x: float) -> float:
    x = float(np.clip(x, -20, 20))
    return 1.0 / (1.0 + np.exp(-x))

def _sigmoid_shifted(x: float, thr: float, k: float) -> float:
    # thr altında ~0, thr üstünde yükselen
    return _sigmoid(k * (x - thr))

def compute_S_layer_structure(
    layers: List[Dict[str, Any]],
    # EŞİKLER: grafiktekiyle uyumlu (değiştirmek istersen tek yer burası)
    slab_thickness_thr_cm: float = 15.0,
) -> Dict[str, Any]:
    """
    Snowpack Layer Structure (weak+slab) tespitini AYNEN kullanır
    ve üstüne S (0..1) üretir.

    Return:
      {
        "S_layer_structure": float,
        "has_weak": bool,
        "has_slab": bool,
        "weak_layer_depth_cm": ...,
        "weak_layer_grain_type": ...,
        "slab_thickness_cm": ...,
        "slab_hardness_avg": ...,
        "scale": "neg"/"pos"
      }
    """
    if not layers or len(layers) < 2:
        return {
            "S_layer_structure": np.nan,
            "has_weak": False,
            "has_slab": False,
            "weak_layer_depth_cm": None,
            "weak_layer_grain_type": None,
            "slab_thickness_cm": None,
            "slab_hardness_avg": None,
            "scale": "neg",
        }

    # ✅ TESPİT AYNEN BURADAN
    pkg = extract_weak_and_slab_package(layers)
    weak = pkg.get("weak")
    slab = pkg.get("slab")
    scale = pkg.get("scale", "neg")

    has_weak = weak is not None
    has_slab = slab is not None

    weak_depth = weak.get("z_top_cm") if weak else None
    weak_gt = weak.get("grain_type") if weak else None

    slab_th = slab.get("thickness_cm") if slab else None
    slab_havg = slab.get("hardness_avg") if slab else None

    # -------------------------
    # ✅ SKORLAMA (0..1)
    # -------------------------
    # 1) weak yoksa: S çok düşük
    if not has_weak:
        S = 0.05
        return {
            "S_layer_structure": float(S),
            "has_weak": False,
            "has_slab": False,
            "weak_layer_depth_cm": None,
            "weak_layer_grain_type": None,
            "slab_thickness_cm": None,
            "slab_hardness_avg": None,
            "scale": scale,
        }

    # 2) weak varsa taban risk var
    # weak derinlik faktörü (yüzeye yakınsa daha riskli)
    z_tops = [l.get("z_top_cm") for l in layers if isinstance(l.get("z_top_cm"), (int, float))]
    H = max(z_tops) if z_tops else None

    weak_score = 0.40  # weak var => taban (0.55 → 0.40 düşürüldü)
    if isinstance(weak_depth, (int, float)) and isinstance(H, (int, float)) and H > 0:
        # z_top küçük => yüzeye yakın => shallow yüksek
        shallow = 1.0 - (float(weak_depth) / float(H))
        weak_score = _clamp01(0.25 + 0.45 * shallow)  # 0.25..0.70 (spread arttı)

    # 3) slab yoksa: sadece weak -> orta risk
    if not has_slab:
        S = 0.60 * weak_score  # 0.70 → 0.60 (daha düşük)
        return {
            "S_layer_structure": float(_clamp01(S)),
            "has_weak": True,
            "has_slab": False,
            "weak_layer_depth_cm": weak_depth,
            "weak_layer_grain_type": weak_gt,
            "slab_thickness_cm": 0.0,
            "slab_hardness_avg": None,
            "scale": scale,
        }

    # 4) slab varsa: thickness + hardness ile güçlendir
    th = float(slab_th) if isinstance(slab_th, (int, float)) else 0.0
    
    # ═══════════════════════════════════════════════════════════════
    # 🆕 HARDNESS GATE (pro_parser.py mantığı)
    # ═══════════════════════════════════════════════════════════════
    # Hardness P-K seviyesinde değilse → slab GERÇEKTEn yok demektir!
    is_hard_enough = False
    if isinstance(slab_havg, (int, float)):
        hv = float(slab_havg)
        if scale == "neg":
            is_hard_enough = (hv <= -4.0)  # P-K: -4 ve daha negatif
        else:
            is_hard_enough = (hv >= 3.0)   # P-K: 3 ve üzeri
    
    if not is_hard_enough:
        # ❌ YUMUŞAK SLAB → Slab yok sayılır!
        S = 0.60 * weak_score  # Sadece weak var gibi davran
        return {
            "S_layer_structure": float(_clamp01(S)),
            "has_weak": True,
            "has_slab": False,  # ← Yumuşak olduğu için False!
            "weak_layer_depth_cm": weak_depth,
            "weak_layer_grain_type": weak_gt,
            "slab_thickness_cm": round(th, 2),
            "slab_hardness_avg": round(float(slab_havg), 2) if isinstance(slab_havg, (int, float)) else None,
            "scale": scale,
        }
    
    # ═══════════════════════════════════════════════════════════════
    # 🆕 THICKNESS BELL CURVE (15-30 cm arası PEAK)
    # ═══════════════════════════════════════════════════════════════
    # Gerçek çığ verileri: ince slab (15-30cm) en riskli!
    # Kalın slab (50+ cm) konsolide olmuş → daha az riskli
    
    if th < 15.0:
        # Çok ince: henüz yeterli slab yok
        thickness_comp = th / 15.0  # 0..1 linear
    elif th <= 30.0:
        # KRİTİK ARALIK: En riskli!
        thickness_comp = 1.0  # MAX RİSK
    elif th <= 50.0:
        # Konsolidasyon başlıyor
        thickness_comp = 1.0 - ((th - 30.0) / 20.0) * 0.5  # 1.0 → 0.5
    else:
        # Kalın, konsolide slab: daha az riskli
        thickness_comp = 0.5 - min(((th - 50.0) / 100.0) * 0.3, 0.3)  # 0.5 → 0.2
    
    thickness_comp = _clamp01(thickness_comp)
    
    # Hardness komponenti (zaten P-K olduğunu biliyoruz)
    hard_comp = 0.5
    if isinstance(slab_havg, (int, float)):
        hv = float(slab_havg)
        if scale == "neg":
            # Daha negatif = daha sert → daha yüksek skor
            hard_comp = _sigmoid_shifted(-hv, thr=4.0, k=1.0)
        else:
            hard_comp = _sigmoid_shifted(hv, thr=3.0, k=1.0)
    
    slab_score = _clamp01(0.15 + 0.50 * thickness_comp + 0.15 * hard_comp)

    # 5) birleşim: weak OR slab (Noisy-OR gibi)
    S = 1.0 - (1.0 - weak_score) * (1.0 - slab_score)
    S = _clamp01(S)

    return {
        "S_layer_structure": float(S),
        "has_weak": True,
        "has_slab": True,
        "weak_layer_depth_cm": weak_depth,
        "weak_layer_grain_type": weak_gt,
        "slab_thickness_cm": round(th, 2),
        "slab_hardness_avg": round(float(slab_havg), 2) if isinstance(slab_havg, (int, float)) else None,
        "scale": scale,
    }

# ============================================================================
# M: METEO TRIGGER (V3 - NOISY-OR + SYNERGY)
# ============================================================================

def compute_M_v3(
    hs_change_24h: float,
    hs_change_3h: float,  # 🆕 Hızlı yükleme
    hs_change_6h: float,  # 🆕 Hızlı yükleme
    wind_speed: float,
    temperature: float,
    temp_change_24h_c: float,
    precip_24h_mm: float,
) -> Dict[str, float]:
    """
    Meteo trigger skoru v3.1 (Noisy-OR + Synergy + Rapid Loading × Temperature)
    
    Components:
        1. loading_snow: 24h kar artışı (base)
        2. wind_slab: rüzgar × yeni kar
        3. warming_rain: ısınma × yağış (3-gate) - AĞIRLIK ARTTI! 0.45 → 0.60
        4. 🆕 rapid_loading: Hızlı yükleme × Sıcaklık faktörü
    
    Final: Noisy-OR + synergy bonus
    
    🎯 TESPİT:
    - 4 Şubat (çığ): Hızlı (19.7 cm/3h) + Orta sıcak (-2°C) → ÇIĞ ✅
    - 5 Şubat (çığ): Yavaş (3.2 cm/3h) + Çok sıcak (0°C) + Warming → ÇIĞ ✅
    - 13 Ocak (yok): Çok hızlı (26.5 cm/3h) + Soğuk (-6°C) → ÇIĞ YOK ❌
    
    Args:
        hs_change_24h: 24h kar değişimi (cm)
        hs_change_3h: 3h kar değişimi (cm) 🆕
        hs_change_6h: 6h kar değişimi (cm) 🆕
        wind_speed: rüzgar hızı (m/s)
        temperature: anlık sıcaklık (°C)
        temp_change_24h_c: 24h sıcaklık değişimi (°C)
        precip_24h_mm: 24h yağış (mm)
    
    Returns:
        {
            "loading_snow_v3": float,
            "wind_slab_v3": float,
            "warming_rain_v3": float,
            "rapid_loading_v3": float,  # 🆕
            "M_meteo_trigger_v3": float
        }
    """
    # Güvenli tip dönüşümleri
    snow24 = float(max(0, hs_change_24h)) if not pd.isna(hs_change_24h) else 0.0
    snow3h = float(max(0, hs_change_3h)) if not pd.isna(hs_change_3h) else 0.0  # 🆕
    snow6h = float(max(0, hs_change_6h)) if not pd.isna(hs_change_6h) else 0.0  # 🆕
    wind = float(wind_speed) if not pd.isna(wind_speed) else 0.0
    temp = float(temperature) if not pd.isna(temperature) else 0.0
    dT24 = float(temp_change_24h_c) if not pd.isna(temp_change_24h_c) else 0.0
    p24 = float(max(0, precip_24h_mm)) if not pd.isna(precip_24h_mm) else 0.0

    # ---------- COMPONENT 1: LOADING SNOW (base 24h) ----------
    # Shifted sigmoid: eşik 3 cm
    load_comp = sigmoid_shifted(snow24, thr=3.0, k=1.5)

    # ---------- COMPONENT 2: WIND SLAB ----------
    # Rüzgar ve kar ayrı shifted sigmoid, sonra çarpım
    wind_comp = sigmoid_shifted(wind, thr=6.0, k=0.8)
    snow_comp = sigmoid_shifted(snow24, thr=1.0, k=1.0)
    windslab_comp = wind_comp * snow_comp

    # ---------- COMPONENT 3: WARMING_RAIN ----------
    # Yağış < 0.5 => 0
    wet_precip = p24 if p24 >= 0.5 else 0.0

    # Isınma: dT24 pozitifse kullan
    warm_signal = max(0.0, dT24)

    # Sıcaklık kapısı (>= -0.5°C)
    temp_gate = 1.0 if temp >= -0.5 else 0.0

    warm_comp = sigmoid_shifted(warm_signal, thr=1.0, k=1.2)
    wet_comp = sigmoid_shifted(wet_precip, thr=0.5, k=2.0)

    warmingrain_comp = temp_gate * warm_comp * wet_comp

    # ---------- 🆕 COMPONENT 4: RAPID LOADING × TEMPERATURE ----------
    """
    KRİTİK MANTIK (Çığ verilerinden öğrenildi):
    - Hızlı yükleme TEK BAŞINA yeterli değil!
    - Kar tipi (sıcaklık) belirleyici:
        • Islak kar (>-2°C): Ağır → Hızlı ezer → Çığ riski yüksek
        • Kuru kar (<-5°C): Hafif → Yavaş sıkışır → Stabilizasyon şansı var
    """
    
    # A) Hızlı yükleme faktörü
    rapid_factor = 0.0
    if snow3h > 15.0:  # 3 saatte 15+ cm
        rapid_factor = 1.0
    elif snow3h > 10.0:  # 3 saatte 10+ cm
        rapid_factor = 0.7
    elif snow6h > 20.0:  # 6 saatte 20+ cm
        rapid_factor = 0.5
    elif snow6h > 15.0:  # 6 saatte 15+ cm
        rapid_factor = 0.3
    
    # B) Sıcaklık faktörü (kar tipi)
    temp_factor = 0.0
    if temp > -2.0:  # Islak kar
        temp_factor = 1.0  # TAM ETKİLİ
    elif temp > -4.0:  # Orta kar
        temp_factor = 0.7
    elif temp > -6.0:  # Soğuk kar
        temp_factor = 0.4
    else:  # Çok soğuk (kuru powder)
        temp_factor = 0.2  # AZ ETKİLİ (stabilizasyon şansı)
    
    # C) Kombine rapid loading riski
    rapidloading_comp = rapid_factor * temp_factor

    # ---------- COMBINE INTO M (NOISY-OR) ----------
    # 🆕 YENİ AĞIRLIKLAR (çığ verilerinden kalibre edildi):
    w_load = 0.40   # 0.45 → 0.40 (azaldı, rapid loading'e yer açtı)
    w_wind = 0.30   # 0.35 → 0.30 (azaldı)
    w_warm = 0.60   # 0.45 → 0.60 (ARTTI! Islak kar çok kritik) ✅
    w_rapid = 0.35  # 🆕 YENİ!

    # Noisy-OR (4 bileşen)
    M_base = 1.0 - (1.0 - w_load * load_comp) * \
                   (1.0 - w_wind * windslab_comp) * \
                   (1.0 - w_warm * warmingrain_comp) * \
                   (1.0 - w_rapid * rapidloading_comp)  # 🆕
    M_base = np.clip(M_base, 0.0, 1.0)

    # Synergy (warming + rapid loading kombinasyonu ekstra tehlikeli!)
    synergy = (
        0.15 * (load_comp * windslab_comp) +
        0.20 * (warmingrain_comp * (load_comp + windslab_comp) / 2.0) +
        0.15 * (warmingrain_comp * rapidloading_comp)  # 🆕 Islak + hızlı = felaket!
    )

    M = np.clip(M_base + synergy, 0.0, 1.0)

    return {
        "loading_snow_v3": float(load_comp),
        "wind_slab_v3": float(windslab_comp),
        "warming_rain_v3": float(warmingrain_comp),
        "rapid_loading_v3": float(rapidloading_comp),  # 🆕
        "M_meteo_trigger_v3": float(M),
    }


# ============================================================================
# FINAL RISK (WEAK+SLAB KONTROLÜ İLE!) 🆕
# ============================================================================

def compute_final_risk_v3(S_result: Dict, M: float) -> Dict[str, Any]:
    """
    Final risk hesabı - WEAK+SLAB kontrolü ile
    
    MANTIK:
      • has_weak=False OR has_slab=False → M'nin etkisi %15'e düşer
      • has_weak=True AND has_slab=True → M tam etkili (Noisy-OR)
    
    Args:
        S_result: compute_S_layer_structure() çıktısı (dict)
                  Must contain: S_layer_structure, has_weak, has_slab
        M: Meteo trigger [0-1]
    
    Returns:
        {
            "risk_score_v3_0_100": float,
            "risk_level_v3": str,
            "core_SM": float,
            "S_snowpack_v3": float,
            "M_meteo_v3": float,
            "M_effective_v3": float,  # Gerçekte kullanılan M
            "has_problem": bool       # Weak+Slab var mı?
        }
    """
    # S_result'tan bilgileri al
    S = S_result.get("S_layer_structure", 0.0)
    has_weak = S_result.get("has_weak", False)
    has_slab = S_result.get("has_slab", False)
    
    # NaN kontrolü
    if pd.isna(S):
        S = 0.0
    if pd.isna(M):
        M = 0.0
    
    S = np.clip(float(S), 0.0, 1.0)
    M = np.clip(float(M), 0.0, 1.0)
    
    # ═══════════════════════════════════════════════════════════════
    # KRİTİK: WEAK+SLAB KONTROLÜ
    # ═══════════════════════════════════════════════════════════════
    
    has_problem = has_weak and has_slab
    
    if not has_problem:
        # WEAK VEYA SLAB YOKSA → M'nin etkisi minimal
        M_effective = M * 0.15  # %85 azaltma
        
        # Basit toplama (S baskın)
        core_SM = np.clip(S + M_effective, 0.0, 1.0)
        
    else:
        # WEAK VE SLAB VARSA → M tam etkili (Noisy-OR)
        M_effective = M
        
        # Noisy-OR: İki bağımsız risk faktörü
        core_SM = 1.0 - (1.0 - S) * (1.0 - M)
    
    risk_0_100 = 100.0 * core_SM
    
    # Risk level
    if risk_0_100 < 20:
        level = "Very Low"
    elif risk_0_100 < 40:
        level = "Low"
    elif risk_0_100 < 60:
        level = "Moderate"
    elif risk_0_100 < 80:
        level = "High"
    else:
        level = "Very High"
    
    return {
        "risk_score_v3_0_100": round(risk_0_100, 2),
        "risk_level_v3": level,
        "core_SM": round(core_SM, 3),
        "S_snowpack_v3": round(S, 3),
        "M_meteo_v3": round(M, 3),
        "M_effective_v3": round(M_effective, 3),  # ← YENİ
        "has_problem": has_problem  # ← YENİ
    }


# ============================================================================
# DATAFRAME İŞLEME 🆕
# ============================================================================

def add_risk_v3_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    DataFrame'e risk v3.1 kolonlarını ekler
    
    🆕 V3.1: RAPID LOADING × TEMPERATURE × WARMING!
    
    Required columns:
        - layers (or layers_y): List of layer dicts (can be string)
        - hs_cm: Kar yüksekliği (3h ve 6h değişimleri hesaplamak için) 🆕
        - hs_change_24h: 24h kar değişimi
        - wind_speed: Rüzgar hızı
        - temperature: Sıcaklık
        - temp_change_24h_c (yoksa hesaplar)
        - precip_24h_mm (yoksa hesaplar)
    
    Returns:
        DataFrame with new columns:
            - hs_change_3h, hs_change_6h 🆕
            - S_snowpack_instability_v3
            - has_weak, has_slab
            - weak_layer_depth_cm, weak_layer_grain_type
            - slab_thickness_cm, slab_hardness_avg
            - loading_snow_v3, wind_slab_v3, warming_rain_v3
            - rapid_loading_v3 🆕
            - M_meteo_trigger_v3
            - risk_score_v3_0_100
            - risk_level_v3
            - core_SM
            - M_effective_v3
            - has_problem
    """
    out = df.copy()

    # Timestamp'i datetime'a çevir
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce")
        out = out.sort_values("timestamp")

    # ========================================================================
    # DERIVE MISSING COLUMNS
    # ========================================================================

    # 🆕 HIZLI YÜKLEME KOLONLARINI HESAPLA (3h ve 6h kar değişimi)
    if "hs_cm" in out.columns:
        out["hs_change_3h"] = out["hs_cm"] - out["hs_cm"].shift(3)
        out["hs_change_6h"] = out["hs_cm"] - out["hs_cm"].shift(6)
        out["hs_change_3h"] = out["hs_change_3h"].fillna(0.0)
        out["hs_change_6h"] = out["hs_change_6h"].fillna(0.0)
    else:
        out["hs_change_3h"] = 0.0
        out["hs_change_6h"] = 0.0

    # temp_change_24h_c yoksa hesapla
    if "temp_change_24h_c" not in out.columns:
        if "temperature" in out.columns:
            out["temp_change_24h_c"] = out["temperature"] - out["temperature"].shift(24)
            out["temp_change_24h_c"] = out["temp_change_24h_c"].fillna(0.0)
        else:
            out["temp_change_24h_c"] = 0.0

    # precip_24h_mm yoksa hesapla
    if "precip_24h_mm" not in out.columns:
        if "precip_mm" in out.columns:
            out["precip_24h_mm"] = out["precip_mm"].rolling(24, min_periods=1).sum()
        else:
            out["precip_24h_mm"] = 0.0

    # ========================================================================
    # S: SNOWPACK (V4 - FRONTEND LOGIC)
    # ========================================================================

    # Layers kolonunu bul
    layers_col = None
    if "layers" in out.columns:
        layers_col = "layers"
    elif "layers_y" in out.columns:
        layers_col = "layers_y"

    if layers_col:
        # String ise parse et
        if out[layers_col].dtype == object:
            out["_parsed_layers"] = out[layers_col].apply(parse_layers)
        else:
            out["_parsed_layers"] = out[layers_col]

        # 🆕 S V4 HESAPLA (FRONTEND LOGIC)
        S_results = out["_parsed_layers"].apply(compute_S_layer_structure)
        
        # S results'u DataFrame kolonlarına dönüştür
        S_df = pd.DataFrame(S_results.tolist(), index=out.index)
        out = pd.concat([out, S_df], axis=1)
        
        # S kolonunu rename et
        out.rename(columns={"S_layer_structure": "S_snowpack_instability_v3"}, inplace=True)
        
        out.drop(columns=["_parsed_layers"], inplace=True)
    else:
        print("⚠️ Warning: 'layers' column not found, S will be NaN")
        out["S_snowpack_instability_v3"] = np.nan
        out["has_weak"] = False
        out["has_slab"] = False

    # ========================================================================
    # M: METEO (V3.1 - WITH RAPID LOADING × TEMPERATURE!) 🆕
    # ========================================================================

    # Her satır için M hesapla
    M_results = []
    for _, row in out.iterrows():
        M_res = compute_M_v3(
            hs_change_24h=row.get("hs_change_24h", 0.0),
            hs_change_3h=row.get("hs_change_3h", 0.0),  # 🆕
            hs_change_6h=row.get("hs_change_6h", 0.0),  # 🆕
            wind_speed=row.get("wind_speed", 0.0),
            temperature=row.get("temperature", 0.0),
            temp_change_24h_c=row.get("temp_change_24h_c", 0.0),
            precip_24h_mm=row.get("precip_24h_mm", 0.0),
        )
        M_results.append(M_res)

    M_df = pd.DataFrame(M_results, index=out.index)
    out = pd.concat([out, M_df], axis=1)

    # ========================================================================
    # FINAL RISK (S_result + M) - YENİ MANTIK! 🆕
    # ========================================================================

    final_results = []
    for _, row in out.iterrows():
        # S_result dict'i oluştur (has_weak, has_slab ile birlikte)
        S_result = {
            "S_layer_structure": row.get("S_snowpack_instability_v3", 0.0),
            "has_weak": row.get("has_weak", False),
            "has_slab": row.get("has_slab", False),
        }
        
        final_res = compute_final_risk_v3(
            S_result=S_result,  # ← Dict geç (float değil!)
            M=row.get("M_meteo_trigger_v3", 0.0),
        )
        final_results.append(final_res)

    final_df = pd.DataFrame(final_results, index=out.index)
    out = pd.concat([out, final_df], axis=1)

    return out


# ============================================================================
# MAIN (TEST)
# ============================================================================

if __name__ == "__main__":
    print("✅ risk_v3.py V3.1 loaded successfully!")
    print("🆕 Features: Rapid Loading × Temperature + Warming boost")
    
    # Test normalize_grain_type
    print("\n🧪 Testing normalize_grain_type:")
    print(f"  403 → {normalize_grain_type(403)}")  # Should be 'FC'
    print(f"  404 → {normalize_grain_type(404)}")  # Should be 'FC'
    print(f"  201 → {normalize_grain_type(201)}")  # Should be 'DF'
    print(f"  101 → {normalize_grain_type(101)}")  # Should be 'PP'
    
    # Test S V4
    test_layers = [
        {"z_bot_cm": 0, "z_top_cm": 10, "grain_type": 403, "hardness": -5, "density_kg_m3": 270, "i": 0},
        {"z_bot_cm": 10, "z_top_cm": 20, "grain_type": 404, "hardness": -5, "density_kg_m3": 280, "i": 1},
        {"z_bot_cm": 20, "z_top_cm": 50, "grain_type": 201, "hardness": -2, "density_kg_m3": 380, "i": 2},
        {"z_bot_cm": 50, "z_top_cm": 100, "grain_type": 101, "hardness": 1, "density_kg_m3": 480, "i": 3},
    ]
    
    print("\n🧪 Testing S V4 (Frontend logic):")
    S_res = compute_S_layer_structure(test_layers)
    print(f"  S: {S_res['S_layer_structure']:.3f}")
    print(f"  has_weak: {S_res['has_weak']}")
    print(f"  has_slab: {S_res['has_slab']}")
    
    # Test M - Scenario 1: Fast loading + warm (4 Şubat style)
    print("\n🧪 Testing M V3.1 - Scenario 1 (4 Şubat: Fast + Warm):")
    M1 = compute_M_v3(
        hs_change_24h=26.0,
        hs_change_3h=19.7,  # HIZLI!
        hs_change_6h=23.2,
        wind_speed=6.2,
        temperature=-2.4,  # ORTA SICAK
        temp_change_24h_c=-0.9,
        precip_24h_mm=31.8,
    )
    print(f"  M: {M1['M_meteo_trigger_v3']:.3f}")
    print(f"  Rapid loading: {M1['rapid_loading_v3']:.3f} (should be high)")
    print(f"  Warming: {M1['warming_rain_v3']:.3f}")
    
    # Test M - Scenario 2: VERY fast loading + cold (13 Ocak style)
    print("\n🧪 Testing M V3.1 - Scenario 2 (13 Ocak: VERY Fast + Cold):")
    M2 = compute_M_v3(
        hs_change_24h=86.7,
        hs_change_3h=26.5,  # ÇOK HIZLI!
        hs_change_6h=52.5,
        wind_speed=7.1,
        temperature=-5.9,  # SOĞUK
        temp_change_24h_c=-3.8,
        precip_24h_mm=104.4,
    )
    print(f"  M: {M2['M_meteo_trigger_v3']:.3f}")
    print(f"  Rapid loading: {M2['rapid_loading_v3']:.3f} (should be LOW despite fast loading!)")
    print(f"  Warming: {M2['warming_rain_v3']:.3f}")
    
    # Test M - Scenario 3: Slow loading + very warm (5 Şubat style)
    print("\n🧪 Testing M V3.1 - Scenario 3 (5 Şubat: Slow + VERY Warm + Warming):")
    M3 = compute_M_v3(
        hs_change_24h=21.4,
        hs_change_3h=3.2,  # YAVAŞ
        hs_change_6h=3.6,
        wind_speed=6.35,
        temperature=-0.3,  # ÇOK SICAK!
        temp_change_24h_c=2.4,  # ISINMA!
        precip_24h_mm=54.7,
    )
    print(f"  M: {M3['M_meteo_trigger_v3']:.3f}")
    print(f"  Rapid loading: {M3['rapid_loading_v3']:.3f} (should be low)")
    print(f"  Warming: {M3['warming_rain_v3']:.3f} (should be HIGH!)")
    
    # Test Final (NO weak+slab)
    print("\n🧪 Testing Final Risk (NO weak+slab):")
    S_result_no = {"S_layer_structure": 0.05, "has_weak": False, "has_slab": False}
    final_no = compute_final_risk_v3(S_result=S_result_no, M=1.0)
    print(f"  Risk: {final_no['risk_score_v3_0_100']:.2f} ({final_no['risk_level_v3']})")
    print(f"  M_effective: {final_no['M_effective_v3']:.3f} (should be ~0.15)")
    print(f"  has_problem: {final_no['has_problem']}")
    
    # Test Final (WITH weak+slab)
    print("\n🧪 Testing Final Risk (WITH weak+slab):")
    S_result_yes = {"S_layer_structure": 0.85, "has_weak": True, "has_slab": True}
    final_yes = compute_final_risk_v3(S_result=S_result_yes, M=1.0)
    print(f"  Risk: {final_yes['risk_score_v3_0_100']:.2f} ({final_yes['risk_level_v3']})")
    print(f"  M_effective: {final_yes['M_effective_v3']:.3f} (should be 1.0)")
    print(f"  has_problem: {final_yes['has_problem']}")
    
    print("\n✅ All tests completed! System ready for avalanche risk assessment.")