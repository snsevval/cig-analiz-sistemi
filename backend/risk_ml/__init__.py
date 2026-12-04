"""
ML-based Avalanche Risk Prediction Module
"""
from .model_inference import calculate_ml_risk_score, get_ml_risk_level

__all__ = ['calculate_ml_risk_score', 'get_ml_risk_level']