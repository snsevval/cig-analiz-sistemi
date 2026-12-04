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

# Model ağırlıkları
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
    return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))


def normalize(x: float, feature_name: str) -> float:
    """Feature normalization"""
    mu = MEAN.get(feature_name, 0)
    std = STD.get(feature_name, 1)
    if std == 0:
        std = 1.0
    return (x - mu) / std


def calculate_ml_risk_score(features: dict) -> float:
    """
    ML modeli ile çığ risk skoru hesapla
    
    Returns:
        float: Risk skoru (0-100)
    """
    try:
        z = BIAS
        
        for feature_name, weight in WEIGHTS.items():
            value = features.get(feature_name, MEAN.get(feature_name, 0))
            z += weight * normalize(value, feature_name)
        
        probability = sigmoid(z)
        risk_score = round(probability * 100, 1)
        
        logger.debug(f"ML Risk: {risk_score}/100")
        return risk_score
        
    except Exception as e:
        logger.error(f"❌ ML risk hesaplama hatası: {e}")
        return 50.0


def get_ml_risk_level(score: float) -> str:
    """Risk skorunu seviyeye çevir"""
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
    """Risk renk kodu"""
    if score < 20:
        return "#10B981"
    elif score < 40:
        return "#FBBF24"
    elif score < 60:
        return "#F97316"
    elif score < 75:
        return "#DC2626"
    else:
        return "#7F1D1D"