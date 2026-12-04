"""
Feature Engineering for ML Model
"""
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


def calculate_derived_features(weather_df: pd.DataFrame, hs_df: pd.DataFrame) -> pd.DataFrame:
    """
    ML modeli için gerekli feature'ları hesapla
    
    Args:
        weather_df: Hava durumu DataFrame (NASA POWER'dan)
            Kolonlar: timestamp, temperature, wind_speed, wind_direction, 
                     humidity, precipitation
        hs_df: Kar yüksekliği DataFrame (Snowpack PRO'dan)
            Kolonlar: timestamp, hs_cm
    
    Returns:
        DataFrame: Tüm feature'ları içeren birleştirilmiş veri
    """
    try:
        logger.info("🔧 Feature engineering başlıyor...")
        
        # 1. İki veriyi timestamp'e göre birleştir
        df = pd.merge(
            hs_df[['timestamp', 'hs_cm']],
            weather_df[['timestamp', 'temperature', 'wind_speed', 'wind_direction', 'precipitation']],
            on='timestamp',
            how='inner'
        )
        
        logger.info(f"📊 Birleştirme sonrası: {len(df)} kayıt")
        
        # Timestamp'e göre sırala
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 2. TÜREV ÖZELLİKLER HESAPLA
        
        # Günlük sıcaklık aralığı (min/max)
        df['date'] = df['timestamp'].dt.date
        daily_temp = df.groupby('date')['temperature'].agg(['min', 'max']).reset_index()
        daily_temp['temp_range'] = daily_temp['max'] - daily_temp['min']
        daily_temp = daily_temp.rename(columns={'min': 'min_sicaklik_C', 'max': 'max_sicaklik_C'})
        
        df = df.merge(daily_temp[['date', 'min_sicaklik_C', 'max_sicaklik_C', 'temp_range']], 
                      on='date', how='left')
        
        # Kar yükseklik değişimleri (1 gün = 24 saat, 3 gün = 72 saat)
        df['hs_change_1d'] = df['hs_cm'].diff(24)  # 24 saat öncesine göre
        df['hs_change_3d'] = df['hs_cm'].diff(72)  # 72 saat öncesine göre
        
        # Yağış 3 günlük rolling toplam (72 saatlik pencere)
        df['precip_3d_sum'] = df['precipitation'].rolling(window=72, min_periods=1).sum()
        
        # Rüzgar 3 günlük max (72 saatlik pencere)
        df['wind_3d_max'] = df['wind_speed'].rolling(window=72, min_periods=1).max()
        # 24 saatlik yağış toplamı (YENİ!) ← BURAYA EKLE
        df['precip_24h'] = df['precipitation'].rolling(window=24, min_periods=1).sum()

        # Yağış tipi (sıcaklık < 0°C ise kar)
        df['yagis_tipi'] = (df['temperature'] < 0).astype(int)
        
        # Proximity (şimdilik sabit - gerçek kullanımda dinamik olabilir)
        # Bu değer "çığ olayına ne kadar yakınız" anlamına geliyor
        # Tahmin modunda: ortalama değer (0.5)
        df['proximity_14'] = 0.5
        
        # 3. KOLON ADLARINI MODELE UYGUN HALETİRE ÇEVİR
        df = df.rename(columns={
            'hs_cm': 'kar_yuksekligi_cm',
            'temperature': 'ort_sicaklik_C',
            'wind_speed': 'ruzgar_hizi_ms',
            'wind_direction': 'ruzgar_yonu_deg',
            'precipitation': 'toplam_yagis_mm'
        })
        
        # 4. EKSİK DEĞERLERİ DOLDUR
        # Forward fill -> backward fill -> 0 ile doldur
        df = df.fillna(method='ffill').fillna(method='bfill').fillna(0)
        
        # Geçici date kolonunu sil
        df = df.drop(columns=['date'])
        
        logger.info(f"✅ Feature engineering tamamlandı: {len(df)} kayıt, {len(df.columns)} feature")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Feature engineering hatası: {e}")
        raise


def prepare_features_for_inference(row: pd.Series) -> dict:
    return {
        "hs_change_1d": float(row.get('hs_change_1d', 0)),
        "hs_change_3d": float(row.get('hs_change_3d', 0)),
        "kar_yuksekligi_cm": float(row.get('kar_yuksekligi_cm', 0)),
        "ort_sicaklik_C": float(row.get('ort_sicaklik_C', 0)),
        "min_sicaklik_C": float(row.get('min_sicaklik_C', 0)),
        "max_sicaklik_C": float(row.get('max_sicaklik_C', 0)),
        "temp_range": float(row.get('temp_range', 0)),
        "toplam_yagis_mm": float(row.get('toplam_yagis_mm', 0)),
        "precip_3d_sum": float(row.get('precip_3d_sum', 0)),
        "ruzgar_hizi_ms": float(row.get('ruzgar_hizi_ms', 0)),
        "wind_3d_max": float(row.get('wind_3d_max', 0)),
        "ruzgar_yonu_deg": float(row.get('ruzgar_yonu_deg', 0)),
        "yagis_tipi": int(row.get('yagis_tipi', 0)),
        "proximity_14": float(row.get('proximity_14', 0.5))
    }