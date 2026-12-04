"""
🤖 AGENT 2: ANALYSIS AGENT
PRO dosyası ve PNG analizi (kar katmanları, risk değerlendirme)
"""

import logging
import cv2
import numpy as np
from pathlib import Path
from typing import Dict

logger = logging.getLogger(__name__)


# Kar tanesi tipleri ve renkleri (Snowpack standartları)
SNOW_TYPES = {
    "PP": {
        "name_tr": "Yağış Taneleri",
        "name_en": "Precipitation Particles",
        "color_rgb": (144, 238, 144),
        "risk_level": "LOW"
    },
    "DF": {
        "name_tr": "Parçalanmış Kar Taneleri",
        "name_en": "Decomposing Fragmented",
        "color_rgb": (34, 139, 34),
        "risk_level": "LOW"
    },
    "RG": {
        "name_tr": "Yuvarlak Taneler",
        "name_en": "Rounded Grains",
        "color_rgb": (255, 182, 193),
        "risk_level": "MODERATE"
    },
    "FC": {
        "name_tr": "Yüzeyli Kristaller",
        "name_en": "Faceted Crystals",
        "color_rgb": (173, 216, 230),
        "risk_level": "MODERATE"
    },
    "DH": {
        "name_tr": "Dip İri Kristalleri",
        "name_en": "Depth Hoar",
        "color_rgb": (0, 0, 139),
        "risk_level": "HIGH"
    },
    "SH": {
        "name_tr": "Yüzey Kırağısı",
        "name_en": "Surface Hoar",
        "color_rgb": (219, 112, 147),
        "risk_level": "HIGH"
    },
    "MF": {
        "name_tr": "Erime Formları",
        "name_en": "Melt Forms",
        "color_rgb": (139, 0, 0),
        "risk_level": "VERY_HIGH"
    },
    "MFcr": {
        "name_tr": "Erime-Donma Kabuğu",
        "name_en": "Melt-Freeze Crust",
        "color_rgb": (139, 0, 0),
        "risk_level": "VERY_HIGH"
    },
    "IF": {
        "name_tr": "Buz Oluşumları",
        "name_en": "Ice Formations",
        "color_rgb": (64, 224, 208),
        "risk_level": "HIGH"
    },
    "PPgp": {
        "name_tr": "Graupel (Yumuşak Dolu)",
        "name_en": "Graupel",
        "color_rgb": (105, 105, 105),
        "risk_level": "MODERATE"
    }
}


class AnalysisAgent:
    """PNG ve PRO dosyası analizi yapan agent"""
    
    def __init__(self):
        self.name = "AnalysisAgent"
        logger.info(f"✅ {self.name} initialized")
    
    def analyze_images(
        self,
        timeline_path: str,
        profile_path: str,
        pro_file_path: str,
        start_date: str,
        end_date: str
    ) -> Dict:
        """
        Timeline ve Profile görsellerini analiz et
        
        Returns:
            {
                "snow_types": {...},
                "risk_level": "YÜKSEK",
                "very_high_risk_percentage": 15.5,
                "high_risk_percentage": 30.2,
                "date_range": "2024-10-01 - 2024-12-15",
                "pro_summary": {...}
            }
        """
        logger.info(f"🔬 [{self.name}] Analyzing images and PRO file...")
        
        try:
            # Timeline görselini analiz et
            timeline_colors = self._analyze_colors(timeline_path)
            
            # Profile görselini analiz et
            profile_colors = self._analyze_colors(profile_path)
            
            # İki analizi birleştir (ortalama al)
            combined_colors = self._combine_analyses(timeline_colors, profile_colors)
            
            # Risk seviyesi hesapla
            risk_data = self._calculate_risk(combined_colors)
            
            # PRO dosyasını parse et (basit)
            pro_summary = self._parse_pro_file(pro_file_path)
            
            result = {
                "snow_types": combined_colors,
                "risk_level": risk_data["overall_risk"],
                "very_high_risk_percentage": risk_data["very_high_pct"],
                "high_risk_percentage": risk_data["high_pct"],
                "moderate_risk_percentage": risk_data["moderate_pct"],
                "low_risk_percentage": risk_data["low_pct"],
                "date_range": f"{start_date} - {end_date}",
                "pro_summary": pro_summary,
                "dominant_types": risk_data["dominant_types"]
            }
            
            logger.info(f"✅ Analysis complete: {risk_data['overall_risk']} risk level")
            logger.info(f"📊 Dominant types: {', '.join(risk_data['dominant_types'][:3])}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ [{self.name}] Analysis error: {e}")
            raise Exception(f"Analysis failed: {e}")
    
    def _analyze_colors(self, img_path: str) -> Dict:
        """OpenCV ile renk analizi (kar tipleri tespiti)"""
        img = cv2.imread(img_path)
        
        if img is None:
            raise Exception(f"Could not read image: {img_path}")
        
        snow_type_pixels = {}
        total_pixels = 0
        
        for snow_type, data in SNOW_TYPES.items():
            mask = self._detect_color(img, data["color_rgb"])
            pixel_count = np.sum(mask > 0)
            snow_type_pixels[snow_type] = pixel_count
            total_pixels += pixel_count
        
        # Yüzdelere çevir
        percentages = {}
        for snow_type, pixel_count in snow_type_pixels.items():
            pct = (pixel_count / total_pixels * 100) if total_pixels > 0 else 0
            percentages[snow_type] = {
                "percentage": round(pct, 2),
                "name_tr": SNOW_TYPES[snow_type]["name_tr"],
                "name_en": SNOW_TYPES[snow_type]["name_en"],
                "risk_level": SNOW_TYPES[snow_type]["risk_level"]
            }
        
        return percentages
    
    def _detect_color(self, img, target_rgb: tuple) -> np.ndarray:
        """RGB renk tespiti (±30 tolerans)"""
        target_bgr = (target_rgb[2], target_rgb[1], target_rgb[0])
        
        lower = np.array([max(0, c - 30) for c in target_bgr])
        upper = np.array([min(255, c + 30) for c in target_bgr])
        
        mask = cv2.inRange(img, lower, upper)
        return mask
    
    def _combine_analyses(self, analysis1: Dict, analysis2: Dict) -> Dict:
        """İki analizi birleştir (ortalama)"""
        combined = {}
        
        for snow_type in SNOW_TYPES.keys():
            pct1 = analysis1.get(snow_type, {}).get("percentage", 0)
            pct2 = analysis2.get(snow_type, {}).get("percentage", 0)
            avg_pct = (pct1 + pct2) / 2
            
            combined[snow_type] = {
                "percentage": round(avg_pct, 2),
                "name_tr": SNOW_TYPES[snow_type]["name_tr"],
                "name_en": SNOW_TYPES[snow_type]["name_en"],
                "risk_level": SNOW_TYPES[snow_type]["risk_level"]
            }
        
        return combined
    
    def _calculate_risk(self, snow_types: Dict) -> Dict:
        """Risk seviyesi hesapla"""
        very_high = sum(
            v["percentage"] for k, v in snow_types.items()
            if SNOW_TYPES[k]["risk_level"] == "VERY_HIGH"
        )
        
        high = sum(
            v["percentage"] for k, v in snow_types.items()
            if SNOW_TYPES[k]["risk_level"] == "HIGH"
        )
        
        moderate = sum(
            v["percentage"] for k, v in snow_types.items()
            if SNOW_TYPES[k]["risk_level"] == "MODERATE"
        )
        
        low = sum(
            v["percentage"] for k, v in snow_types.items()
            if SNOW_TYPES[k]["risk_level"] == "LOW"
        )
        
        # Genel risk seviyesi
        if very_high > 30:
            overall_risk = "ÇOK YÜKSEK"
        elif very_high > 15 or high > 40:
            overall_risk = "YÜKSEK"
        elif high > 20 or moderate > 50:
            overall_risk = "ORTA"
        else:
            overall_risk = "DÜŞÜK"
        
        # Dominant tipler (en yüksek 5)
        sorted_types = sorted(
            snow_types.items(),
            key=lambda x: x[1]["percentage"],
            reverse=True
        )
        dominant_types = [
            f"{v['name_tr']} (%{v['percentage']:.1f})"
            for k, v in sorted_types[:5]
            if v["percentage"] > 5
        ]
        
        return {
            "overall_risk": overall_risk,
            "very_high_pct": round(very_high, 2),
            "high_pct": round(high, 2),
            "moderate_pct": round(moderate, 2),
            "low_pct": round(low, 2),
            "dominant_types": dominant_types
        }
    
    def _parse_pro_file(self, pro_file_path: str) -> Dict:
        """PRO dosyasından temel bilgileri çıkar"""
        try:
            with open(pro_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            lines = content.split('\n')
            
            # Basit parse (header bilgileri)
            station_id = "Unknown"
            max_depth = 0
            layer_count = 0
            
            for line in lines:
                if 'station_id' in line.lower():
                    parts = line.split('=')
                    if len(parts) > 1:
                        station_id = parts[1].strip()
                
                if line.startswith('0500') or line.startswith('0501'):
                    layer_count += 1
                    try:
                        depth = float(line.split()[4])
                        max_depth = max(max_depth, depth)
                    except:
                        pass
            
            return {
                "station_id": station_id,
                "max_depth_cm": round(max_depth, 2),
                "layer_count": layer_count,
                "file_size": len(content)
            }
            
        except Exception as e:
            logger.warning(f"⚠️ PRO parse error: {e}")
            return {
                "station_id": "Unknown",
                "max_depth_cm": 0,
                "layer_count": 0,
                "file_size": 0
            }