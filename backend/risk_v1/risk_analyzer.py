# backend/risk_analyzer.py

import pandas as pd
import numpy as np
from typing import Dict, List


def calculate_avalanche_risk(
    temperature: float,
    wind_speed: float,
    wind_direction: float,
    hs_cm: float,
    hs_change_24h: float,
    hs_change_72h: float,
    slope: float,
    aspect_degrees: float,
    precipitation: float = 0
) -> Dict:
    """
    Gelişmiş çığ risk değerlendirmesi (European Avalanche Danger Scale)
    ⭐ 4-5 Şubat 2020 gerçek çığ verilerine göre kalibre edildi
    
    Args:
        temperature: Sıcaklık (°C)
        wind_speed: Rüzgar hızı (m/s)
        wind_direction: Rüzgar yönü (0-360°)
        hs_cm: Kar yüksekliği (cm)
        hs_change_24h: 24 saatteki kar değişimi (cm)
        hs_change_72h: 72 saatteki kar değişimi (cm)
        slope: Eğim (derece)
        aspect_degrees: Yamaç yönelimi (0-360°)
        precipitation: Yağış miktarı (mm)
    
    Returns:
        {
            "risk_score": int (0-10),
            "risk_level": str,
            "risk_class": int (1-5),
            "components": {...}
        }
    """
    
    # 1. STRUCTURAL RISK (Kar paketi kararlılığı)
    structural_risk = 0
    
    # Sıcaklık gradyanı (0°C kritik nokta)
    if -1 <= temperature <= 1:
        structural_risk += 3  # Erime-donma döngüsü
    elif temperature > 1:
        structural_risk += 2  # Islak kar
    elif temperature < -10:
        structural_risk += 1  # Kırılgan kar kristalleri
    
    #  ISLAK/AĞIR KAR 
    if -1 <= temperature <= 2:  # 0°C civarı
        if precipitation > 5 or hs_change_24h > 10:  # Yoğun kar yağışı
            structural_risk += 2  # Islak ağır kar!
    
    # 2. LOADING RISK (Kar yükleme hızı)
    loading_risk = 0
    
    # 24 saatlik kar artışı (hızlı yükleme)
    if hs_change_24h > 50:
        loading_risk += 4  # Çok hızlı
    elif hs_change_24h > 30:
        loading_risk += 3
    elif hs_change_24h > 15:
        loading_risk += 2
    elif hs_change_24h > 5:
        loading_risk += 1
    
    # 72 saatlik kümülatif yükleme
    if hs_change_72h > 100:
        loading_risk += 2  # Ağır kar paketi
    elif hs_change_72h > 50:
        loading_risk += 1
    
    # 3. TRIGGER RISK (Tetikleyici faktörler)
    trigger_risk = 0
    
    # Rüzgar yükleme
    if wind_speed > 25:
        trigger_risk += 3  # Yoğun kar taşınımı
    elif wind_speed > 15:
        trigger_risk += 2
    elif wind_speed > 10:
        trigger_risk += 1
    
    #  DURGUN HAVA RİSKİ (Slab oluşumu)
    if wind_speed < 3:  # Durgun hava - tabaka halinde birikim
        if hs_change_24h > 15:  # + Kar yağıyor
            trigger_risk += 3  # SLAB OLUŞUMU! (4 Şubat senaryosu)
    
    # Yağmur üzerine kar (en tehlikeli)
    if precipitation > 10 and temperature > 0:
        trigger_risk += 2
    
    # 4. TERRAIN RISK (Arazi özellikleri)
    terrain_risk = 0
    
    # Eğim (30-45° kritik bölge)
    if 30 <= slope <= 45:
        terrain_risk = 4  # En riskli
    elif 25 <= slope < 30:
        terrain_risk = 3
    elif 45 < slope <= 50:
        terrain_risk = 3
    elif slope > 50:
        terrain_risk = 2  # Çok dik, kar tutmaz
    else:
        terrain_risk = 1
    
    # Derin kar paketi
    if hs_cm > 200:
        terrain_risk += 1
    
    # 5. ASPECT + RÜZGAR ETKİLEŞİMİ
    aspect_risk = 0
    
    # Rüzgar yönü ile aspect arasındaki fark
    wind_aspect_diff = abs(wind_direction - aspect_degrees)
    if wind_aspect_diff > 180:
        wind_aspect_diff = 360 - wind_aspect_diff
    
    # Lee side (rüzgar arkası) - kar birikimi
    if 135 <= wind_aspect_diff <= 225:  # ±45° rüzgar arkası
        aspect_risk += 3  # Maksimum kar yığılması
    elif 90 <= wind_aspect_diff < 135 or 225 < wind_aspect_diff <= 270:
        aspect_risk += 2  # Kısmi yükleme
    
    # Güney yamaç + ısınma = erime
    if 135 <= aspect_degrees <= 225:  # Güney yönlü
        if temperature > 0:
            aspect_risk += 2  # Islak çığ riski
    
    # Kuzey yamaç = soğuk, kırılgan kar
    if 315 <= aspect_degrees or aspect_degrees <= 45:  # Kuzey yönlü
        if temperature < -10:
            aspect_risk += 1  # Toz kar instabilitesi
    
    # SLAB ÇIĞ ÖZEL
    slab_bonus = 0
    
    # Kritik kombinasyon: 0°C + durgun hava + orta kar yağışı + kritik eğim
    if -1 <= temperature <= 2:  # 0°C civarı
        if wind_speed < 3:  # Durgun hava
            if 15 <= hs_change_24h <= 50:  # Orta hız birikim (slab için ideal)
                if 20 <= slope <= 45:  # Kritik eğim
                    slab_bonus = 3  # GARANTİ SLAB ÇIĞI!
    
    # TOPLAM RİSK SKORU
    total_risk = (
        structural_risk + 
        loading_risk + 
        trigger_risk + 
        terrain_risk + 
        aspect_risk +
        slab_bonus  # ⭐ YENİ!
    )
    
    # Normalize (0-10)
    risk_score = min(total_risk, 10)
    
    # European Avalanche Danger Scale (1-5)
    if risk_score >= 9:
        risk_level = "ÇOK YÜKSEK"
        risk_class = 5
    elif risk_score >= 7:
        risk_level = "YÜKSEK"
        risk_class = 4
    elif risk_score >= 5:
        risk_level = "ORTA"
        risk_class = 3
    elif risk_score >= 3:
        risk_level = "DÜŞÜK"
        risk_class = 2
    else:
        risk_level = "ÇOK DÜŞÜK"
        risk_class = 1
    
    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "risk_class": risk_class,
        "components": {
            "structural": structural_risk,
            "loading": loading_risk,
            "trigger": trigger_risk,
            "terrain": terrain_risk,
            "aspect": aspect_risk,
            "slab_bonus": slab_bonus  # ⭐ YENİ!
        }
    }


def analyze_risk(
    hs_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    slope: float,
    aspect_degrees: float = 180.0
) -> pd.DataFrame:
    """
    Risk analizi yap
    
    Args:
        hs_df: Kar yüksekliği DataFrame (timestamp, hs_cm)
        weather_df: Hava durumu DataFrame (timestamp, temperature, wind_speed, wind_direction, precipitation)
        slope: Eğim (derece)
        aspect_degrees: Yamaç yönelimi (derece)
    
    Returns:
        Risk analizi DataFrame
    """

    # 🔍 DEBUG - MERGE ÖNCESI
    print(f"🔍 hs_df shape: {hs_df.shape}")
    print(f"🔍 weather_df shape: {weather_df.shape}")
    print(f"🔍 hs_df timestamps sample:\n{hs_df['timestamp'].head()}")
    print(f"🔍 weather_df timestamps sample:\n{weather_df['timestamp'].head()}")
    
    # Merge dataframes
    df = pd.merge(hs_df, weather_df, on='timestamp', how='inner')
    
    # Kar yüksekliği değişimleri
    df['hs_change_24h'] = df['hs_cm'].diff(periods=24).fillna(0)
    df['hs_change_72h'] = df['hs_cm'].diff(periods=72).fillna(0)

    df['precip_24h'] = df['precipitation'].rolling(window=24, min_periods=1).sum().fillna(0)

    
    # Sabit değerler
    df['slope'] = slope
    df['aspect_degrees'] = aspect_degrees

    # Aspect adını hesapla
    def get_aspect_name(degrees):
        if 337.5 <= degrees or degrees < 22.5:
            return "Kuzey"
        elif 22.5 <= degrees < 67.5:
            return "Kuzeydoğu"
        elif 67.5 <= degrees < 112.5:
            return "Doğu"
        elif 112.5 <= degrees < 157.5:
            return "Güneydoğu"
        elif 157.5 <= degrees < 202.5:
            return "Güney"
        elif 202.5 <= degrees < 247.5:
            return "Güneybatı"
        elif 247.5 <= degrees < 292.5:
            return "Batı"
        else:
            return "Kuzeybatı"

    df['aspect_name'] = get_aspect_name(aspect_degrees)
    
    # Precipitation yoksa ekle
    if 'precipitation' not in df.columns:
        df['precipitation'] = 0
    
    # Risk analizi (her satır için)
    risk_results = df.apply(
        lambda row: calculate_avalanche_risk(
            temperature=row['temperature'],
            wind_speed=row['wind_speed'],
            wind_direction=row.get('wind_direction', 0),
            hs_cm=row['hs_cm'],
            hs_change_24h=row['hs_change_24h'],
            hs_change_72h=row['hs_change_72h'],
            slope=row['slope'],
            aspect_degrees=row['aspect_degrees'],
            precipitation=row.get('precipitation', 0)
        ),
        axis=1
    )
    
    # Risk sonuçlarını DataFrame'e ekle
    df['risk_score'] = risk_results.apply(lambda x: x['risk_score'])
    df['risk_level'] = risk_results.apply(lambda x: x['risk_level'])
    df['risk_class'] = risk_results.apply(lambda x: x['risk_class'])
    
    # Risk bileşenleri
    df['risk_structural'] = risk_results.apply(lambda x: x['components']['structural'])
    df['risk_loading'] = risk_results.apply(lambda x: x['components']['loading'])
    df['risk_trigger'] = risk_results.apply(lambda x: x['components']['trigger'])
    df['risk_terrain'] = risk_results.apply(lambda x: x['components']['terrain'])
    df['risk_aspect'] = risk_results.apply(lambda x: x['components']['aspect'])
    
    return df


def get_risk_summary(risk_df: pd.DataFrame) -> Dict:
    """
    Risk analizinin özetini döndür
    """
    if risk_df.empty:
        return {}
    
    # Kritik dönemler (risk_score >= 7)
    critical = risk_df[risk_df['risk_score'] >= 7]
    
    return {
        "total_hours": len(risk_df),
        "max_risk_score": int(risk_df['risk_score'].max()),
        "avg_risk_score": float(risk_df['risk_score'].mean()),
        "high_risk_hours": len(critical),
        "risk_distribution": {
            "very_low": int((risk_df['risk_class'] == 1).sum()),
            "low": int((risk_df['risk_class'] == 2).sum()),
            "moderate": int((risk_df['risk_class'] == 3).sum()),
            "high": int((risk_df['risk_class'] == 4).sum()),
            "very_high": int((risk_df['risk_class'] == 5).sum())
        },
        "critical_periods": critical[
            ['timestamp', 'risk_score', 'risk_level', 'temperature', 
             'wind_speed', 'hs_cm', 'hs_change_24h']
        ].head(10).to_dict('records')
    }