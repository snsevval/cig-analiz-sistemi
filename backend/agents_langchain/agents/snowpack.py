"""
Snowpack Structure Agent - SNOWPACK katman yapısını analiz eder
"""

import logging
from typing import Dict, List, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re

logger = logging.getLogger(__name__)

class SnowpackAgent:
    """
    Kritik günlerdeki kar yapısını DETAYLI analiz eder
    """
    
    def __init__(self, llm):
        self.llm = llm
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """Sen bir kar paketi yapısı uzmanısın.
            SNOWPACK model çıktılarını analiz edip çığ riski açısından yorumluyorsun.
            
            SADECE JSON formatında cevap ver!
            
            JSON'da şu alanlar olmalı:
            - per_day_analysis: Liste (her kritik gün için detaylı analiz)
            - overall_structure_evolution: Genel kar yapısı evrimi (Türkçe)
            - persistent_weak_layers: Kalıcı zayıf katmanlar varsa açıklama (Türkçe)
            - summary: Özet (Türkçe)
            
            per_day_analysis formatı:
            [
                {{
                    "date": "2020-02-05",
                    "weak_layer_assessment": "Zayıf katman değerlendirmesi",
                    "slab_assessment": "Slab değerlendirmesi",
                    "structure_stability": "critical/unstable/stable",
                    "failure_probability": "high/medium/low"
                }}
            ]"""),
            
            ("human", """Kritik Günlerdeki Kar Yapısı:

        {critical_snowpack_details}

        Her gün için kar yapısı risklerini detaylı analiz et.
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
                "overall_structure_evolution": f"Parse hatası: {str(e)}",
                "persistent_weak_layers": "Analiz tamamlanamadı",
                "summary": "Kar yapısı analizi hatası"
            }
    
    def _prepare_snowpack_details(
        self,
        critical_days: List[Dict],
        pro_data_map: Dict
    ) -> List[Dict]:
        """
        Her kritik gün için snowpack structure detaylarını hazırla
        """
        snowpack_details = []
        
        for day_info in critical_days:
            date = day_info['date']
            pro_day = pro_data_map.get(date, [])
            
            # Temel bilgiler
            detail = {
                'date': date,
                'risk_max': day_info.get('risk_max', 0),
                'S_score_max': day_info.get('S_max', 0),
                'S_score_avg': day_info.get('S_avg', 0),
            }
            
            if not pro_day:
                # PRO data yok
                detail.update({
                    'pro_data_available': False,
                    'slab_detected': False,
                    'note': 'SNOWPACK data not available for this day'
                })
                snowpack_details.append(detail)
                continue
            
            # Slab detection analizi
            slabs = [p for p in pro_day if p.get('slab_present', False)]
            
            if slabs:
                # Slab var - en kritik timestamp'i al (genelde ilk slab)
                critical_ts = slabs[0]
                
                # Weak layer grain type normalization
                grain_type = critical_ts.get('weak_layer_grain_type')
                grain_str = str(grain_type) if grain_type is not None else 'Unknown'
                
                detail.update({
                    'pro_data_available': True,
                    'slab_detected': True,
                    'slab_count': len(slabs),
                    'weak_layer_depth_cm': critical_ts.get('weak_layer_depth_cm'),
                    'weak_layer_grain_type': grain_str,
                    'slab_thickness_cm': critical_ts.get('slab_thickness_cm'),
                    'slab_hardness_avg': critical_ts.get('slab_hardness_avg'),
                    'layer_count': len(critical_ts.get('layers', [])),
                    
                    # Değerlendirme
                    'shallow_weak_layer': (
                        critical_ts.get('weak_layer_depth_cm', 100) < 50
                    ),
                    'thick_slab': (
                        critical_ts.get('slab_thickness_cm', 0) > 30
                    ),
                    'hard_slab': (
                        critical_ts.get('slab_hardness_avg', 0) > 3
                    )
                })
            else:
                # Slab yok ama PRO data var
                detail.update({
                    'pro_data_available': True,
                    'slab_detected': False,
                    'note': 'No slab structure detected'
                })
            
            snowpack_details.append(detail)
        
        return snowpack_details
    
    def analyze(
        self,
        enriched_context: Dict,
        data_analysis: Dict
    ) -> Dict[str, Any]:
        """
        Kritik günlerdeki kar yapısını analiz et
        """
        try:
            logger.info("❄️ Analyzing snowpack structure...")
            
            # Kritik günleri al (top 10)
            critical_days = data_analysis['critical_days'][:10]
            pro_data_map = enriched_context['pro_data_map']
            
            if not critical_days:
                logger.warning("⚠️ No critical days found!")
                return {
                    "per_day_analysis": [],
                    "overall_structure_evolution": "Kritik gün tespit edilmedi",
                    "persistent_weak_layers": "N/A",
                    "summary": "Kar yapısı analizi için yeterli kritik gün bulunamadı"
                }
            
            logger.info(f"   • Analyzing {len(critical_days)} critical days")
            logger.info(f"   • PRO data available for {len(pro_data_map)} days")
            
            # ==========================================
            # DETAYLI SNOWPACK VERİSİ HAZIRLAMA
            # ==========================================
            
            snowpack_details = self._prepare_snowpack_details(
                critical_days,
                pro_data_map
            )
            
            logger.info(f"   • Snowpack details prepared for {len(snowpack_details)} days")
            
            # Kaç günde slab var?
            slabs_detected = sum(1 for d in snowpack_details if d.get('slab_detected', False))
            logger.info(f"   • Slab detected in {slabs_detected}/{len(snowpack_details)} days")
            
            # ==========================================
            # LLM ANALİZİ
            # ==========================================
            
            messages = self.prompt.format_messages(
                critical_snowpack_details=json.dumps(
                    snowpack_details,
                    indent=2,
                    ensure_ascii=False,
                    default=str
                )
            )
            
            result = self.llm.invoke(messages)
            analysis = self._extract_json(result.content)
            
            logger.info(f"✅ Snowpack analysis complete")
            
            # Ensure per_day_analysis is a list
            if not isinstance(analysis.get('per_day_analysis'), list):
                analysis['per_day_analysis'] = []
            
            return {
                'per_day_analysis': analysis.get('per_day_analysis', []),
                'overall_structure_evolution': analysis.get('overall_structure_evolution', 'Analiz tamamlandı'),
                'persistent_weak_layers': analysis.get('persistent_weak_layers', 'N/A'),
                'summary': analysis.get('summary', 'Kar yapısı analizi tamamlandı'),
                
                # RAW DATA (PDF için gerekirse)
                'snowpack_details': snowpack_details
            }
            
        except Exception as e:
            logger.error(f"❌ Snowpack analysis error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "per_day_analysis": [],
                "overall_structure_evolution": f"Analiz hatası: {str(e)}",
                "persistent_weak_layers": "N/A",
                "summary": "Kar yapısı analizi tamamlanamadı",
                "snowpack_details": []
            }