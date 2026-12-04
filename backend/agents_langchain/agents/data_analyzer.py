"""
Data Analyzer Agent - Risk verilerini istatistiksel olarak analiz eder
"""

import logging
from typing import Dict, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re

logger = logging.getLogger(__name__)

class DataAnalyzerAgent:
    """
    Ham risk verilerini analiz eder ve trend/volatilite yorumlar
    NOT: Critical days artık preprocessor'da hesaplanıyor!
    """
    
    def __init__(self, llm):
        self.llm = llm
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """Sen bir veri analisti uzmanısın. 
            Çığ risk verilerini istatistiksel olarak analiz edip YORUMLUYORSUN.
            
            SADECE JSON formatında cevap ver, başka açıklama ekleme!
            
            JSON formatı:
            - summary: Genel özet (2-3 cümle, Türkçe)
            - key_findings: Liste (3-5 önemli bulgu, Türkçe)
            - risk_progression: Risk periyot boyunca nasıl ilerledi? (Türkçe)
            - concern_level: low/moderate/high/critical"""),
            
            ("human", """Risk Analizi Verileri:

GENEL İSTATİSTİKLER:
- Toplam Gün: {total_days}
- Kritik Gün Sayısı: {critical_days_count}
- Ortalama Risk: {risk_avg:.1f}/100
- Maksimum Risk: {risk_max:.1f}/100
- 70+ Risk Gün: {days_above_70}
- 60+ Risk Gün: {days_above_60}

TREND ANALİZİ:
- Trend Yönü: {trend}
- Volatilite: {volatility}
- Standart Sapma: {std_dev:.1f}

KRİTİK GÜNLER (Top 5):
{critical_days_sample}

Bu verileri yorumlayıp SADECE JSON formatında döndür.
JSON'da şu alanlar olmalı: summary, key_findings, risk_progression, concern_level""")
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
                "summary": f"Parse hatası: {str(e)}",
                "key_findings": [],
                "risk_progression": "Analiz tamamlanamadı",
                "concern_level": "unknown"
            }
    
    def _calculate_trend(self, daily_aggregated: Dict) -> str:
        """Trend hesapla: ilk 7 gün vs son 7 gün"""
        sorted_days = sorted(daily_aggregated.keys())
        
        if len(sorted_days) < 14:
            # Yeterli veri yok, tüm veriyi yarı yarıya böl
            mid = len(sorted_days) // 2
            first_half = sorted_days[:mid]
            second_half = sorted_days[mid:]
        else:
            first_half = sorted_days[:7]
            second_half = sorted_days[-7:]
        
        first_avg = sum(daily_aggregated[d]['risk_avg'] for d in first_half) / len(first_half)
        second_avg = sum(daily_aggregated[d]['risk_avg'] for d in second_half) / len(second_half)
        
        diff = second_avg - first_avg
        
        if diff > 10:
            return "increasing"
        elif diff < -10:
            return "decreasing"
        else:
            return "stable"
    
    def _calculate_volatility(self, daily_aggregated: Dict) -> tuple:
        """Volatilite hesapla: (level: str, std_dev: float)"""
        all_risks = [stats['risk_max'] for stats in daily_aggregated.values()]
        
        mean_risk = sum(all_risks) / len(all_risks)
        variance = sum((r - mean_risk) ** 2 for r in all_risks) / len(all_risks)
        std_dev = variance ** 0.5
        
        if std_dev > 20:
            level = "high"
        elif std_dev > 10:
            level = "medium"
        else:
            level = "low"
        
        return level, std_dev
    
    def analyze(self, enriched_context: Dict) -> Dict[str, Any]:
        """
        Enriched context'i alır, trend/volatilite yorumu yapar
        """
        try:
            logger.info("📊 Analyzing risk data trends...")
            
            daily_aggregated = enriched_context['daily_aggregated']
            statistics = enriched_context['statistics']
            critical_days = enriched_context['critical_days']
            
            # ==========================================
            # TREND & VOLATİLİTE HESAPLAMA (Matematiksel)
            # ==========================================
            
            trend = self._calculate_trend(daily_aggregated)
            volatility, std_dev = self._calculate_volatility(daily_aggregated)
            
            logger.info(f"   • Trend: {trend}")
            logger.info(f"   • Volatility: {volatility} (σ={std_dev:.1f})")
            
            # ==========================================
            # LLM YORUMU (Qualitative)
            # ==========================================
            
            # Top 5 kritik gün
            critical_sample = [
                {
                    'date': d['date'],
                    'risk_max': d['risk_max'],
                    'high_risk_hours': d['high_risk_hours']
                }
                for d in critical_days[:5]
            ]
            
            messages = self.prompt.format_messages(
                total_days=statistics['total_days'],
                critical_days_count=statistics['critical_days_count'],
                risk_avg=statistics['risk_avg_overall'],
                risk_max=statistics['risk_max_overall'],
                days_above_70=statistics['days_above_70'],
                days_above_60=statistics['days_above_60'],
                trend=trend,
                volatility=volatility,
                std_dev=std_dev,
                critical_days_sample=json.dumps(critical_sample, indent=2, ensure_ascii=False)
            )
            
            result = self.llm.invoke(messages)
            analysis = self._extract_json(result.content)
            
            logger.info(f"✅ Data analysis complete")
            
            return {
                # NUMERIC (diğer agent'lar için)
                'trend': trend,
                'volatility': volatility,
                'std_dev': std_dev,
                'critical_days': critical_days,  # Pass through
                'daily_aggregated': daily_aggregated,
                
                # TEXT (PDF için)
                'summary': analysis.get('summary', 'Analiz tamamlandı'),
                'key_findings': analysis.get('key_findings', []),
                'risk_progression': analysis.get('risk_progression', ''),
                'concern_level': analysis.get('concern_level', 'unknown')
            }
            
        except Exception as e:
            logger.error(f"❌ Data analysis error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "trend": "unknown",
                "volatility": "unknown",
                "std_dev": 0,
                "critical_days": enriched_context.get('critical_days', []),
                "daily_aggregated": enriched_context.get('daily_aggregated', {}),
                "summary": f"Analiz hatası: {str(e)}",
                "key_findings": [],
                "risk_progression": "",
                "concern_level": "unknown"
            }