"""
ML Model Inference - Avalanche Risk Score Calculation
"""
import numpy as np
import pandas as pd
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Model dosyalarının yolu
MODEL_DIR = Path(__file__).parent / "models"

# CSV'lerden öğrenilmiş değerleri yükle
try:
    MEAN = pd.read_csv(MODEL_DIR / "scaler_mean.csv", index_col=0)["mean"].to_dict()
    STD = pd.read_csv(MODEL_DIR / "scaler_std.csv", index_col=0)["std"].to_dict()
    BIAS = float(pd.read_csv(MODEL_DIR / "model_intercept.csv")["intercept"].iloc[0])
    logger.info("✅ ML model dosyaları yüklendi")
except Exception as e:
    logger.error(f"❌ Model dosyaları yüklenemedi: {e}")
    raise

# Model ağırlıkları (öğrenilmiş)
WEIGHTS = {
    "proximity_14": 4.420339,
    "hs_change_1d": 0.699742,
    "wind_3d_max": 0.417967,
    "toplam_yagis_mm": 0.367816,
    "precip_3d_sum": 0.324447,
    "ruzgar_yonu_deg": 0.189629,
    "temp_range": 0.176779,
    "yagis_tipi": 0.149929,
    "ort_sicaklik_C": 0.139051,
    "ruzgar_hizi_ms": -0.076669,
    "max_sicaklik_C": -0.081248,
    "min_sicaklik_C": -0.183255,
    "kar_yuksekligi_cm": -0.192419,
    "hs_change_3d": -0.779688,
}


def sigmoid(z: float) -> float:
    """Sigmoid activation function"""
    return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))  # Overflow koruması


def normalize(x: float, feature_name: str) -> float:
    """Feature normalization (standardization)"""
    mu = MEAN.get(feature_name, 0)
    std = STD.get(feature_name, 1)
    if std == 0:
        std = 1.0
    return (x - mu) / std


def calculate_ml_risk_score(features: dict) -> float:
    """
    ML modeli ile çığ risk skoru hesapla
    
    Args:
        features: dict containing:
            - hs_change_1d: 1 günlük kar değişimi (cm)
            - hs_change_3d: 3 günlük kar değişimi (cm)
            - kar_yuksekligi_cm: Kar yüksekliği (cm)
            - ort_sicaklik_C: Ortalama sıcaklık (°C)
            - min_sicaklik_C: Minimum sıcaklık (°C)
            - max_sicaklik_C: Maximum sıcaklık (°C)
            - temp_range: Sıcaklık aralığı (°C)
            - toplam_yagis_mm: Günlük yağış (mm)
            - precip_3d_sum: 3 günlük toplam yağış (mm)
            - ruzgar_hizi_ms: Rüzgar hızı (m/s)
            - wind_3d_max: 3 günlük max rüzgar (m/s)
            - ruzgar_yonu_deg: Rüzgar yönü (derece)
            - yagis_tipi: Yağış tipi (0=yağmur, 1=kar)
            - proximity_14: Çığ olayına yakınlık (0-1)
    
    Returns:
        float: Risk skoru (0-100)
    """
    try:
        z = BIAS
        
        # Her feature için ağırlıklı toplam
        for feature_name, weight in WEIGHTS.items():
            # Feature değerini al, yoksa ortalama kullan
            value = features.get(feature_name, MEAN.get(feature_name, 0))
            
            # Normalize et ve ağırlıkla çarp
            z += weight * normalize(value, feature_name)
        
        # Sigmoid ile olasılığa çevir
        probability = sigmoid(z)
        
        # 0-100 skalasına çevir
        risk_score = round(probability * 100, 1)
        
        logger.debug(f"ML Risk hesaplandı: {risk_score}/100")
        return risk_score
        
    except Exception as e:
        logger.error(f"❌ ML risk hesaplama hatası: {e}")
        return 50.0  # Hata durumunda orta risk döndür


def get_ml_risk_level(score: float) -> str:
    """
    Risk skorunu seviyeye çevir
    
    Args:
        score: Risk skoru (0-100)
    
    Returns:
        str: Risk seviyesi
    """
    if score < 20:
        return "VERY LOW"
    elif score < 40:
        return "LOW"
    elif score < 60:
        return "MODERATE"
    elif score < 75:
        return "HIGH"
    else:
        return "EXTREME"


def get_risk_color(score: float) -> str:
    """Risk skoruna göre renk kodu döndür"""
    if score < 20:
        return "#10B981"  # Yeşil
    elif score < 40:
        return "#FBBF24"  # Sarı
    elif score < 60:
        return "#F97316"  # Turuncu
    elif score < 75:
        return "#DC2626"  # Kırmızı
    else:
        return "#7F1D1D"  # Koyu kırmızı