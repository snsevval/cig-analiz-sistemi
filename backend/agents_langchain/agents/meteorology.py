"""
Meteorology Expert Agent - Hava durumu verilerini yorumlar
"""

import logging
from typing import Dict, List, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re

logger = logging.getLogger(__name__)

class MeteorologyAgent:
    """
    Kritik günlerdeki meteorolojik koşulları DETAYLI analiz eder
    """
    
    def __init__(self, llm):
        self.llm = llm
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """Sen bir meteoroloji uzmanısın. 
            Çığ riski bağlamında kritik günlerdeki hava durumu verilerini analiz ediyorsun.
            
            SADECE JSON formatında cevap ver!
            
            JSON'da şu alanlar olmalı:
            - per_day_analysis: Liste (her kritik gün için detaylı analiz)
            - overall_patterns: Genel meteorolojik paternler (Türkçe)
            - most_dangerous_combination: En tehlikeli meteorolojik kombinasyon (Türkçe)
            - summary: Özet (Türkçe)
            
            per_day_analysis formatı:
            [
                {{
                    "date": "2020-02-05",
                    "temperature_impact": "Sıcaklık etkisi açıklaması",
                    "wind_impact": "Rüzgar etkisi açıklaması",
                    "precipitation_impact": "Kar yağışı etkisi açıklaması",
                    "dominant_trigger": "loading/wind_slab/warming/mixed"
                }}
            ]"""),
            
            ("human", """Kritik Günlerdeki Meteorolojik Koşullar:

        {critical_weather_details}

        Her gün için meteorolojik risk faktörlerini detaylı analiz et.
        SADECE JSON formatında döndür.""")
        ])
            
    def _extract_json(self, content: str) -> dict:
        """JSON'u temizle ve parse et"""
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
            logger.error(f"Raw content: {content[:500]}")
            return {
                "per_day_analysis": [],
                "overall_patterns": f"Parse hatası: {str(e)}",
                "most_dangerous_combination": "Analiz tamamlanamadı",
                "summary": "Meteoroloji analizi hatası"
            }
    
    def _prepare_weather_details(self, critical_days: List[Dict]) -> List[Dict]:
        """
        Her kritik gün için meteorolojik detayları hazırla
        """
        weather_details = []
        
        for day_info in critical_days:
            date = day_info['date']
            hourly = day_info.get('hourly_data', [])
            
            if not hourly:
                continue
            
            # Sıcaklık analizi
            temps = [h['temp'] for h in hourly]
            temp_crosses_zero = any(t > 0 for t in temps) and any(t < 0 for t in temps)
            temp_above_zero_hours = sum(1 for t in temps if t > 0)
            
            # Rüzgar analizi
            winds = [h['wind'] for h in hourly]
            high_wind_hours = sum(1 for w in winds if w > 15)
            extreme_wind_hours = sum(1 for w in winds if w > 25)
            
            # Kar yağışı analizi
            precips = [h['precip'] for h in hourly]
            heavy_precip_hours = sum(1 for p in precips if p > 5)
            extreme_precip_hours = sum(1 for p in precips if p > 10)
            
            # Dominant trigger belirleme
            triggers = []
            if day_info.get('precip_total', 0) > 30:
                triggers.append('loading')
            if high_wind_hours >= 3:
                triggers.append('wind_slab')
            if temp_crosses_zero or temp_above_zero_hours >= 3:
                triggers.append('warming')
            
            dominant_trigger = '/'.join(triggers) if triggers else 'mixed'
            
            weather_details.append({
                'date': date,
                'risk_max': day_info.get('risk_max', 0),
                'high_risk_hours': day_info.get('high_risk_hours', 0),
                
                # Sıcaklık
                'temp_min': day_info.get('temp_min', 0),
                'temp_max': day_info.get('temp_max', 0),
                'temp_avg': day_info.get('temp_avg', 0),
                'temp_crosses_zero': temp_crosses_zero,
                'temp_above_zero_hours': temp_above_zero_hours,
                
                # Rüzgar
                'wind_max': day_info.get('wind_max', 0),
                'wind_avg': day_info.get('wind_avg', 0),
                'high_wind_hours': high_wind_hours,
                'extreme_wind_hours': extreme_wind_hours,
                
                # Kar yağışı
                'precip_total': day_info.get('precip_total', 0),
                'precip_max_hourly': day_info.get('precip_max_hourly', 0),
                'heavy_precip_hours': heavy_precip_hours,
                'extreme_precip_hours': extreme_precip_hours,
                
                # Değerlendirme
                'rapid_loading': day_info.get('precip_total', 0) > 30,
                'sustained_wind': high_wind_hours >= 3,
                'warming_event': temp_crosses_zero or temp_above_zero_hours >= 3,
                'dominant_trigger': dominant_trigger
            })
        
        return weather_details
    
    def analyze(
        self,
        enriched_context: Dict,
        data_analysis: Dict
    ) -> Dict[str, Any]:
        """
        Kritik günlerdeki meteorolojik koşulları analiz et
        """
        try:
            logger.info("🌡️ Analyzing meteorological conditions...")
            
            # Kritik günleri al (top 10)
            critical_days = data_analysis['critical_days'][:10]
            
            if not critical_days:
                logger.warning("⚠️ No critical days found!")
                return {
                    "per_day_analysis": [],
                    "overall_patterns": "Kritik gün tespit edilmedi",
                    "most_dangerous_combination": "N/A",
                    "summary": "Meteorolojik risk analizi için yeterli kritik gün bulunamadı"
                }
            
            logger.info(f"   • Analyzing {len(critical_days)} critical days")
            
            # ==========================================
            # DETAYLI HAVA DURUMU VERİSİ HAZIRLAMA
            # ==========================================
            
            weather_details = self._prepare_weather_details(critical_days)
            
            logger.info(f"   • Weather details prepared for {len(weather_details)} days")
            
            # ==========================================
            # LLM ANALİZİ (Batch)
            # ==========================================
            
            messages = self.prompt.format_messages(
                critical_weather_details=json.dumps(
                    weather_details,
                    indent=2,
                    ensure_ascii=False,
                    default=str
                )
            )
            
            result = self.llm.invoke(messages)
            analysis = self._extract_json(result.content)
            
            logger.info(f"✅ Meteorology analysis complete")
            
            # Ensure per_day_analysis is a list
            if not isinstance(analysis.get('per_day_analysis'), list):
                analysis['per_day_analysis'] = []
            
            return {
                'per_day_analysis': analysis.get('per_day_analysis', []),
                'overall_patterns': analysis.get('overall_patterns', 'Analiz tamamlandı'),
                'most_dangerous_combination': analysis.get('most_dangerous_combination', 'N/A'),
                'summary': analysis.get('summary', 'Meteorolojik analiz tamamlandı'),
                
                # RAW DATA (PDF için gerekirse)
                'weather_details': weather_details
            }
            
        except Exception as e:
            logger.error(f"❌ Meteorology analysis error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "per_day_analysis": [],
                "overall_patterns": f"Analiz hatası: {str(e)}",
                "most_dangerous_combination": "N/A",
                "summary": "Meteoroloji analizi tamamlanamadı",
                "weather_details": []
            }