"""
Risk Packet Builder - Ham veriyi LLM için kompakt pakete çevirir
Amaç: LLM hesaplama yapmasın, sadece yazma yapsın
"""

from typing import Dict, Any


def build_risk_packet(day: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ham kritik gün verisini → Structured Risk Packet
    
    Girdi: Data preprocessor'dan gelen ham veri (sayılar, kodlar)
    Çıktı: LLM için hazır açıklamalar (insan dili)
    """
    
    # ══════════════════════════════════════════════════════════════
    # ZAYIF TABAKA (WEAK LAYER)
    # ══════════════════════════════════════════════════════════════
    grain_type = day.get('weak_layer_grain_type', '')
    depth = day.get('weak_layer_depth_cm', 0)
    
    # Grain type → İnsan dili
    grain_explanations = {
        'FC': 'FC (Faceted Crystals - köşeli kristal): Düşük sıcaklık gradyanlı oluşum, kohezyon direnci minimal, yatay kayma düzlemi potansiyeli',
        'DH': 'DH (Depth Hoar - tabla kristal): Kar tabanında oluşan büyük kristaller, neredeyse sıfır kohezyon, en tehlikeli tip',
        'SH': 'SH (Surface Hoar - yüzey kırağısı): Soğuk gecelerde yüzeyde oluşur, gömüldükten sonra ince ama yıkıcı kayma düzlemi',
        'PP': 'PP (Taze kar): Yeni düşmüş, stabil',
        'RG': 'RG (Yuvarlak taneler): Sinterleme tamamlanmış, güvenli',
    }
    
    grain_str = str(grain_type)
    if grain_str and len(grain_str) >= 1:
        first_digit = int(grain_str[0]) if grain_str[0].isdigit() else 0
        grain_labels = {1: 'PP', 2: 'DF', 3: 'RG', 4: 'FC', 5: 'DH', 6: 'SH', 7: 'MF/Cr', 8: 'IF'}
        grain_label = grain_labels.get(first_digit, 'Bilinmiyor')
    else:
        grain_label = 'Bilinmiyor'
    
    grain_desc = grain_explanations.get(grain_label, grain_label)
    
    # Derinlik açıklaması
    if depth < 80:
        depth_desc = f"{depth:.0f}cm (sığ - yüzeye yakın, minimal tetikleyici yeter)"
    elif depth < 150:
        depth_desc = f"{depth:.0f}cm (orta derinlik - standart hassasiyet)"
    else:
        depth_desc = f"{depth:.0f}cm (derin - gömülü, büyük yük gerekir)"
    
    weak_layer_full = f"{grain_desc}, {depth_desc}"
    
    # ══════════════════════════════════════════════════════════════
    # SLAB (ÜST KATMAN)
    # ══════════════════════════════════════════════════════════════
    slab_thickness = day.get('slab_thickness_cm', 0)
    slab_hardness = day.get('slab_hardness_avg', 0)
    slab_present = day.get('slab_present', False)
    
    # Thickness → Bell curve pozisyonu
    if slab_thickness < 7:
        thick_desc = f"{slab_thickness:.1f}cm (çok ince - kırılacak kütle yok)"
    elif 7 <= slab_thickness <= 30:
        thick_desc = f"{slab_thickness:.1f}cm (KRİTİK ARALIK - bell curve tepesi, maksimum risk)"
    elif 30 < slab_thickness <= 50:
        thick_desc = f"{slab_thickness:.1f}cm (konsolidasyon başlıyor - risk azalıyor)"
    else:
        thick_desc = f"{slab_thickness:.1f}cm (kalın - stabilize)"
    
    # Hardness açıklaması
    if slab_hardness <= -4.0:
        hard_desc = f"P-K sertlik seviyesi ({slab_hardness:.2f}) - kırılacak kadar sert, tetiklemeye hazır"
    elif slab_hardness == 0:
        hard_desc = "Slab yok veya ölçüm yok"
    else:
        hard_desc = f"Yumuşak ({slab_hardness:.2f}) - slab kriterlerini karşılamıyor"
    
    slab_full = f"{thick_desc}, {hard_desc}"
    
    # Yapı hazır mı?
    structure_ready = "YAPI HAZIR: Zayıf tabaka + sert slab birlikte mevcut, tetikleyici bekleniyor" if slab_present else "YAPI EKSİK: Slab yok veya yetersiz, sadece zayıf tabaka var"
    
    # ══════════════════════════════════════════════════════════════
    # METEOROLOJİK TETİKLEYİCİLER
    # ══════════════════════════════════════════════════════════════
    
    # Loading
    snow_24h = day.get('raw_snow_24h_cm', 0)
    loading_score = day.get('loading_snow_v3', 0)
    if snow_24h > 3:
        loading_desc = f"{snow_24h:.1f}cm/24h (eşiğin {snow_24h/3:.1f} katı) → Zayıf tabakanın üzerine ani yük, taşıma kapasitesi aşılabilir"
    else:
        loading_desc = f"{snow_24h:.1f}cm/24h (eşik altı, minimal etki)"
    
    # Warming / Rain
    temp = day.get('raw_temperature_c', 0)
    temp_change = day.get('raw_temp_change_24h', 0)
    precip = day.get('raw_precip_24h_mm', 0)
    warming_score = day.get('warming_rain_v3', 0)
    
    if warming_score > 0.3:
        warming_desc = f"Sıcaklık {temp:.1f}°C'ye yükseldi ({temp_change:+.1f}°C ısınma), {precip:.1f}mm sıcak yağış → Su infiltrasyonu bağları çözer, kar ağırlaşır (ıslak kar 2-3x ağır)"
    else:
        warming_desc = f"Sıcaklık {temp:.1f}°C (ısınma minimal veya yok)"
    
    # Wind
    wind_speed = day.get('raw_wind_speed_ms', 0)
    wind_score = day.get('wind_slab_v3', 0)
    if wind_score > 0.3:
        wind_desc = f"{wind_speed:.1f}m/s rüzgar karı heterojen taşıdı → Lokal yoğunlaşma, düzensiz slab oluşumu"
    else:
        wind_desc = f"{wind_speed:.1f}m/s (rüzgar minimal)"
    
    # Rapid Loading
    snow_3h = day.get('raw_snow_3h_cm', 0)
    rapid_score = day.get('rapid_loading_v3', 0)
    if rapid_score > 0.3:
        rapid_desc = f"{snow_3h:.1f}cm/3h hızlı birikim → Stabilizasyon zamanı yok, ani stres"
    else:
        rapid_desc = "Hızlı yükleme yok"
    
    # Dominant faktör
    factors = {
        'Loading': day.get('loading_snow_v3', 0) * 0.40,
        'Warming': day.get('warming_rain_v3', 0) * 0.60,
        'Wind': day.get('wind_slab_v3', 0) * 0.30,
        'Rapid': day.get('rapid_loading_v3', 0) * 0.35
    }
    dominant_name = max(factors.items(), key=lambda x: x[1])[0]
    dominant_value = factors[dominant_name]
    dominant_full = f"{dominant_name} (katkı: {dominant_value:.3f}, en yüksek etki)"
    
    # ══════════════════════════════════════════════════════════════
    # FİZİKSEL MEKANİZMA İPUÇLARI
    # ══════════════════════════════════════════════════════════════
    
    # Tetikleyici zinciri (dominant faktöre göre)
    if dominant_name == 'Warming':
        chain = "Isınma → Su infiltrasyonu → Bağ zayıflaması → Kar ağırlaşması → Islak slab kayması"
    elif dominant_name == 'Loading':
        chain = "Ani kar yüklemesi → Stres birikimi → Taşıma kapasitesi aşımı → Kırılma propagasyonu"
    elif dominant_name == 'Wind':
        chain = "Rüzgar taşıması → Lokal yoğunlaşma → Heterojen slab → Zayıf noktalar oluşumu"
    else:
        chain = "Hızlı yükleme → Stabilizasyon eksikliği → Ani stres → Erken kırılma"
    
    # Thickness'a göre kırılma modu
    if 7 <= slab_thickness <= 30:
        failure_mode = "Kritik kalınlık - kütle yeterli ama stabilize değil, kolayca tetiklenebilir"
    elif slab_thickness < 7:
        failure_mode = "İnce slab - kırılacak kütle minimal ama tetiklenirse yine de tehlikeli"
    else:
        failure_mode = "Kalın slab - konsolide ama büyük kütle nedeniyle yüksek momentum"
    
    # ══════════════════════════════════════════════════════════════
    # FİNAL PAKET
    # ══════════════════════════════════════════════════════════════
    return {
        # Meta
        "date": day.get('date', '?'),
        "time": day.get('time', ''),
        "risk_score": day.get('risk_score', 0),
        
        # Kar yapısı
        "structure": {
            "weak_layer": weak_layer_full,
            "slab": slab_full,
            "ready": structure_ready
        },
        
        # Tetikleyiciler
        "triggers": {
            "loading": loading_desc,
            "warming": warming_desc,
            "wind": wind_desc,
            "rapid": rapid_desc,
            "dominant": dominant_full
        },
        
        # Mekanizma ipuçları
        "mechanism_hints": {
            "trigger_chain": chain,
            "failure_mode": failure_mode,
            "depth_context": depth_desc,
            "thickness_context": thick_desc
        }
    }


def build_risk_packets_batch(critical_days):
    """Tüm kritik günler için paket üret"""
    return [build_risk_packet(day) for day in critical_days]