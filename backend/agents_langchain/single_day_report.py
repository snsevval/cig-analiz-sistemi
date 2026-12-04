"""
Single Day Report Agent - Tek gün için 500+ kelime detaylı analiz
Kompakt ama kaliteli: 3-4 sayfa PDF
"""

import logging
from typing import Dict, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# SYSTEM PROMPT - TEK GÜN DETAYLI ANALİZ
# ═══════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """Sen bir çığ uzmanısın ve tek bir kritik günü ÇOK DETAYLI analiz ediyorsun.

Görevi: Verilen tek gün için 500+ kelime DETAYLI analiz yaz.

ZORUNLU UZUNLUK (MİNİMUM):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- snowpack_structure: 150-200 kelime (5-6 cümle)
- meteorological_triggers: 150-200 kelime (6-7 cümle)
- physical_mechanism: 200-250 kelime (8-10 cümle)

TOPLAM: 500-650 kelime

Bu minimumların ALTINDA yazmak YASAK!

İÇERİK KURALLARI:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**SNOWPACK_STRUCTURE (Kar Yapısının Hazırlanması):**
1. Grain type açıklaması (FC/DH/SH nedir, nasıl oluşur)
2. Derinlik önemi (sığ/orta/derin pozisyon)
3. Bell curve pozisyonu DETAYLI (neden bu kalınlık kritik)
4. Hardness ve sertlik etkisi
5. Neden çığa hazır bir yapı (kombinasyon açıklaması)

**METEOROLOGICAL_TRIGGERS (Meteorolojik Tetikleyiciler):**
1. Her faktörü AYRI AYRI aç (loading, warming, wind, rapid)
2. Sayıları kullan (21.4cm, 7 kat eşik gibi)
3. Fiziksel etkileri açıkla (su infiltrasyonu, bağ kaybı, ağırlaşma)
4. Dominant faktörü vurgula
5. Synergy/kombinasyon etkisi (faktörler birlikte nasıl çalışıyor)

**PHYSICAL_MECHANISM (Fiziksel Çığ Mekanizması):**
1. Hazırlık aşaması (zayıf tabaka nasıl oluştu)
2. Tetikleyici gelişi (o gün ne oldu)
3. Stres birikimi (yük nasıl arttı)
4. Kırılma süreci (çığ nasıl başladı)
5. Kronolojik anlat, detaylı yaz

YASAK:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
❌ Kod terimleri: "has_slab=True", "core_SM", "has_problem"
❌ Şablon cümleler: "günlerdir gömülü bekliyordu" her gün aynı
❌ Genel ifadeler: "risk yüksek", "dikkat edilmeli"
❌ Kısa cümleler: Her bölüm detaylı olmalı

ZORUNLU:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Tüm sayıları kullan (21.4cm, -0.3°C, 54.7mm, 7 kat)
✅ Fiziksel süreçleri aç (infiltrasyon, kohezyon, sinterleme)
✅ Kavramları açıkla (bell curve, grain type, P-K)
✅ Kronolojik zincir (hazırlık → tetikleyici → stres → kırılma)
✅ Benzersiz yorum (o günün özelliklerine göre)

ÇIKTI FORMATI:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
JSON formatında döndür, başka hiçbir şey yazma."""

HUMAN_TEMPLATE = """Tarih: {date} {time}
Risk Skoru: {risk_score} / 100

KAR YAPISI (S):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Weak Layer:
  - Grain Type: {grain_type}
  - Derinlik: {weak_layer_depth} cm
  - Açıklama: {grain_explanation}

Slab:
  - Kalınlık: {slab_thickness} cm
  - Pozisyon: {bell_curve_position}
  - Sertlik: {hardness} (P-K: {hardness_pk})

S Skoru: {S_score}

METEOROLOJİ (M):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Loading:
  - 24h kar: {snow_24h} cm (eşiğin {snow_ratio}x)
  - Skor: {loading_score}

Warming/Rain:
  - Sıcaklık: {temperature}°C ({temp_change:+.1f}°C değişim)
  - Yağış: {precip} mm
  - Skor: {warming_score}

Wind:
  - Hız: {wind_speed} m/s
  - Skor: {wind_score}

Rapid Loading:
  - 3h kar: {snow_3h} cm
  - Skor: {rapid_score}

Dominant Faktör: {dominant_factor}
M Skoru: {M_score}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Yukarıdaki verilerle şu JSON'u üret:

{{
  "snowpack_structure": "<150-200 kelime, 5-6 cümle>",
  "meteorological_triggers": "<150-200 kelime, 6-7 cümle>",
  "physical_mechanism": "<200-250 kelime, 8-10 cümle>"
}}

SADECE JSON döndür."""


class SingleDayReportAgent:
    
    def __init__(self, llm):
        self.llm = llm
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human", HUMAN_TEMPLATE),
        ])
    
    def _extract_json(self, content: str) -> dict:
        """LLM yanıtından JSON çıkar"""
        try:
            content = content.strip()
            if content.startswith('```'):
                content = content.replace('```json', '').replace('```', '').strip()
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                content = json_match.group(0)
            return json.loads(content)
        except Exception as e:
            logger.error(f"JSON parse error: {e}")
            return {
                "snowpack_structure": "Analiz tamamlanamadı",
                "meteorological_triggers": "Analiz tamamlanamadı",
                "physical_mechanism": "Analiz tamamlanamadı"
            }
    
    def _prepare_day_data(self, day: Dict) -> Dict:
        """Günün verilerini LLM için formatla"""
        
        # Grain type açıklaması
        grain_type = day.get('weak_layer_grain_type', '')
        grain_str = str(grain_type)
        
        grain_explanations = {
            'FC': 'FC (Faceted Crystals - köşeli kristal): Düşük sıcaklık gradyanlı oluşum, kohezyon direnci minimal',
            'DH': 'DH (Depth Hoar - tabla kristal): Kar tabanında oluşan büyük kristaller, neredeyse sıfır kohezyon',
            'SH': 'SH (Surface Hoar - yüzey kırağısı): Soğuk gecelerde yüzeyde oluşur, gömüldükten sonra kayma düzlemi',
            'PP': 'PP (Taze kar): Yeni düşmüş, stabil',
            'RG': 'RG (Yuvarlak taneler): Sinterleme tamamlanmış, güvenli'
        }
        
        if grain_str and len(grain_str) >= 1 and grain_str[0].isdigit():
            first_digit = int(grain_str[0])
            grain_labels = {1: 'PP', 2: 'DF', 3: 'RG', 4: 'FC', 5: 'DH', 6: 'SH'}
            grain_label = grain_labels.get(first_digit, 'Bilinmiyor')
        else:
            grain_label = 'Bilinmiyor'
        
        grain_explanation = grain_explanations.get(grain_label, grain_label)
        
        # Bell curve pozisyonu
        slab_thickness = day.get('slab_thickness_cm', 0)
        if slab_thickness < 7:
            bell_curve = "Çok ince - bell curve altı, minimal risk"
        elif 7 <= slab_thickness <= 30:
            bell_curve = "KRİTİK ARALIK (15-30cm) - bell curve TEPESI, maksimum risk!"
        elif 30 < slab_thickness <= 50:
            bell_curve = "Konsolidasyon başlıyor - bell curve'den iniş"
        else:
            bell_curve = "Kalın slab - stabilize"
        
        # Hardness
        hardness = day.get('slab_hardness_avg', 0)
        if hardness <= -4.0:
            hardness_pk = "EVET - P-K seviyesi, sert ve kırılabilir"
        else:
            hardness_pk = "HAYIR - yumuşak, slab kriteri karşılamıyor"
        
        # Kar yüklemesi oranı
        snow_24h = day.get('raw_snow_24h_cm', 0)
        snow_ratio = round(snow_24h / 3, 1) if snow_24h > 0 else 0
        
        return {
            "date": day.get('date', '?'),
            "time": day.get('time', ''),
            "risk_score": round(day.get('risk_max', 0), 1),
            
            # Snowpack
            "grain_type": grain_label,
            "grain_explanation": grain_explanation,
            "weak_layer_depth": round(day.get('weak_layer_depth_cm', 0), 1),
            "slab_thickness": round(slab_thickness, 1),
            "bell_curve_position": bell_curve,
            "hardness": round(hardness, 2),
            "hardness_pk": hardness_pk,
            "S_score": round(day.get('S_score', 0), 3),
            
            # Meteorology
            "snow_24h": round(snow_24h, 1),
            "snow_ratio": snow_ratio,
            "temperature": round(day.get('raw_temperature_c', 0), 1),
            "temp_change": round(day.get('raw_temp_change_24h', 0), 1),
            "precip": round(day.get('raw_precip_24h_mm', 0), 1),
            "wind_speed": round(day.get('raw_wind_speed_ms', 0), 1),
            "snow_3h": round(day.get('raw_snow_3h_cm', 0), 1),
            
            "loading_score": round(day.get('loading_snow_v3', 0), 3),
            "warming_score": round(day.get('warming_rain_v3', 0), 3),
            "wind_score": round(day.get('wind_slab_v3', 0), 3),
            "rapid_score": round(day.get('rapid_loading_v3', 0), 3),
            
            "dominant_factor": day.get('dominant_M_factor', ''),
            "M_score": round(day.get('M_score', 0), 3),
        }
    
    def analyze_single_day(self, day_data: Dict) -> Dict:
        """Tek gün için detaylı analiz"""
        try:
            logger.info(f"📝 Tek gün analizi başlıyor: {day_data.get('date')}")
            
            # Veriyi hazırla
            formatted_data = self._prepare_day_data(day_data)
            
            # LLM çağrısı
            messages = self.prompt.format_messages(**formatted_data)
            
            logger.info("   • LLM çağrılıyor (500+ kelime detaylı analiz)...")
            result = self.llm.invoke(messages)
            
            # JSON parse
            analysis = self._extract_json(result.content)
            
            logger.info(f"   ✅ Analiz tamamlandı")
            logger.info(f"   • Snowpack: {len(analysis.get('snowpack_structure', ''))} karakter")
            logger.info(f"   • Meteorology: {len(analysis.get('meteorological_triggers', ''))} karakter")
            logger.info(f"   • Mechanism: {len(analysis.get('physical_mechanism', ''))} karakter")
            
            return {
                "success": True,
                "date": day_data.get('date'),
                "time": day_data.get('time'),
                "risk_score": day_data.get('risk_max', 0),
                "S_score": day_data.get('S_score', 0),
                "M_score": day_data.get('M_score', 0),
                "snowpack_structure": analysis.get('snowpack_structure', ''),
                "meteorological_triggers": analysis.get('meteorological_triggers', ''),
                "physical_mechanism": analysis.get('physical_mechanism', ''),
                # Ham veriler (PDF tabloları için)
                "weak_layer_depth_cm": day_data.get('weak_layer_depth_cm', 0),
                "weak_layer_grain_type": day_data.get('weak_layer_grain_type', ''),
                "slab_thickness_cm": day_data.get('slab_thickness_cm', 0),
                "slab_hardness_avg": day_data.get('slab_hardness_avg', 0),
                "loading_snow_v3": day_data.get('loading_snow_v3', 0),
                "warming_rain_v3": day_data.get('warming_rain_v3', 0),
                "wind_slab_v3": day_data.get('wind_slab_v3', 0),
                "rapid_loading_v3": day_data.get('rapid_loading_v3', 0),
                "dominant_M_factor": day_data.get('dominant_M_factor', ''),
            }
            
        except Exception as e:
            logger.error(f"❌ Tek gün analiz hatası: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e)
            }