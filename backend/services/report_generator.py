
import pandas as pd
import numpy as np
from typing import List, Dict, Any

def detect_risk_periods(df: pd.DataFrame, threshold: float = 50) -> List[Dict[str, Any]]:
    """
    DataFrame'den risk periyotlarını tespit et
    
    Args:
        df: Risk data DataFrame
        threshold: Minimum risk score (0-100)
    
    Returns:
        List of risk periods with metadata
    """
    
    risk_periods = []
    current_period = None
    
    for idx, row in df.iterrows():
        risk_score = row.get('risk_score_v3_0_100', 0)
        
        if risk_score > threshold:
            if current_period is None:
                # Yeni periyot başlat
                current_period = {
                    'id': f"RP-{len(risk_periods) + 1}",
                    'start_time': row['timestamp'],
                    'start_idx': idx,
                    'peak_risk': risk_score,
                    'data_points': [row.to_dict()]
                }
            else:
                # Mevcut periyoda ekle
                current_period['data_points'].append(row.to_dict())
                if risk_score > current_period['peak_risk']:
                    current_period['peak_risk'] = risk_score
        else:
            if current_period is not None:
                # Periyodu kapat
                _finalize_period(current_period)
                risk_periods.append(current_period)
                current_period = None
    
    # Son periyodu kapat (eğer varsa)
    if current_period is not None:
        _finalize_period(current_period)
        risk_periods.append(current_period)
    
    print(f"📊 Risk Period Summary:")
    for rp in risk_periods:
        print(f"  {rp['id']}: {rp['start_time']} - {rp['end_time']} "
              f"({rp['duration_hours']}h, peak: {rp['peak_risk']:.1f})")
    
    return risk_periods

def _finalize_period(period: Dict[str, Any]) -> None:
    """
    Periyot bilgilerini tamamla
    """
    data_points = period['data_points']
    
    period['end_time'] = data_points[-1]['timestamp']
    period['duration_hours'] = len(data_points)
    
    # Ortalamalar
    period['avg_risk'] = np.mean([d['risk_score_v3_0_100'] for d in data_points])
    
    # Trend (basit: ilk vs son)
    risk_values = [d['risk_score_v3_0_100'] for d in data_points]
    if len(risk_values) >= 2:
        slope = (risk_values[-1] - risk_values[0]) / len(risk_values)
        if slope > 2:
            period['trend'] = "artıyor"
        elif slope < -2:
            period['trend'] = "azalıyor"
        else:
            period['trend'] = "stabil"
    else:
        period['trend'] = "stabil"
    
    # Risk level
    period['risk_level'] = _categorize_risk(period['peak_risk'])
    
    # Snowpack özeti (ilk saatin verisi)
    first = data_points[0]
    period['snowpack_summary'] = {
        'has_weak_layer': first.get('has_weak', False),
        'weak_layer_depth_cm': first.get('weak_layer_depth_cm'),
        'weak_layer_grain_type': first.get('weak_layer_grain_type'),
        'has_slab': first.get('has_slab', False),
        'slab_thickness_cm': first.get('slab_thickness_cm'),
        'slab_hardness_avg': first.get('slab_hardness_avg'),
    }
    
    # Meteo özeti
    period['meteo_summary'] = {
        'loading_avg': np.mean([d.get('loading_snow_v3', 0) for d in data_points]),
        'wind_slab_avg': np.mean([d.get('wind_slab_v3', 0) for d in data_points]),
        'warming_avg': np.mean([d.get('warming_rain_v3', 0) for d in data_points]),
    }

def _categorize_risk(score: float) -> str:
    """
    Risk skorunu kategorize et
    """
    if score < 20:
        return "Çok Düşük"
    elif score < 40:
        return "Düşük"
    elif score < 60:
        return "Orta"
    elif score < 80:
        return "Yüksek"
    else:
        return "Çok Yüksek"