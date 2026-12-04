"""
🤖 AGENT 3: REPORT AGENT
Groq API ile Türkçe akademik rapor yazma uzmanı
"""

import logging
import requests
import os
from typing import Dict

logger = logging.getLogger(__name__)


class ReportAgent:
    """Groq API kullanarak akademik rapor yazan agent"""
    
    def __init__(self, groq_api_key: str):
        self.name = "ReportAgent"
        self.api_key = groq_api_key
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.3-70b-versatile"
        
        if not self.api_key:
            logger.warning(f"⚠️ [{self.name}] GROQ_API_KEY not set!")
        else:
            logger.info(f"✅ {self.name} initialized (Groq Llama 3.3 70B)")
    
    def write_academic_report(
        self,
        analysis_data: Dict,
        station_name: str,
        start_date: str,
        end_date: str
    ) -> str:
        """
        Groq API ile TÜRKÇE akademik rapor yaz
        
        Args:
            analysis_data: Analysis Agent'tan gelen veri
            station_name: İstasyon adı
            start_date: Başlangıç tarihi
            end_date: Bitiş tarihi
            
        Returns:
            Türkçe akademik rapor metni
        """
        logger.info(f"📝 [{self.name}] Writing academic report with Groq...")
        
        if not self.api_key:
            raise Exception("GROQ_API_KEY not configured!")
        
        # Analiz verisini hazırla
        snow_types = analysis_data.get("snow_types", {})
        risk_level = analysis_data.get("risk_level", "BİLİNMİYOR")
        very_high_pct = analysis_data.get("very_high_risk_percentage", 0)
        high_pct = analysis_data.get("high_risk_percentage", 0)
        dominant_types = analysis_data.get("dominant_types", [])
        
        # Kritik kar tipleri
        critical_info = ", ".join(dominant_types) if dominant_types else "Belirgin katman yok"
        
        # Prompt oluştur
        prompt = f"""Sen bir kar bilimi ve çığ riski alanında uzman bir akademisyensin.

Aşağıdaki verilerden TÜRKÇE akademik bir çığ riski değerlendirme raporu yazacaksın.

📍 İSTASYON: {station_name}
📅 TARİH ARALIĞI: {start_date} → {end_date}
⚠️ RİSK SEVİYESİ: {risk_level}

📊 SNOWPACK ANALİZİ:
Dominant Kar Tipleri: {critical_info}
Çok Yüksek Risk Katmanları: {very_high_pct:.1f}%
Yüksek Risk Katmanları: {high_pct:.1f}%

📋 RAPOR YAPISI (Her biri açık başlık olarak):

1. YÖNETİCİ ÖZETİ
   - 2-3 cümle, özet değerlendirme

2. METEOROLOJİK KOŞULLAR
   - Hava sıcaklığı ve yağış analizi
   - Rüzgar ve nem koşulları
   - Mevsimsel etkenler

3. KAR ÖRTÜSÜ YAPISAL ANALİZİ
   - Kar katmanlarının bileşimi
   - Zayıf tabakalar ve tehlike noktaları
   - Kristal yapıları ve dönüşümler

4. ÇIĞ RİSK DEĞERLENDİRMESİ
   - Mevcut risk seviyesi analizi
   - Tetikleyici faktörler
   - Kritik bölgeler

5. ÖNERİLER
   - Operasyonel öneriler
   - Güvenlik tedbirleri
   - İzleme stratejileri

6. SONUÇ
   - Genel değerlendirme
   - Gelecek öngörüsü

⚠️ KURALLAR:
- SADECE TÜRKÇE yazacaksın
- Formal akademik ton kullan
- Bilimsel terminoloji kullan
- Her bölüm için 2-3 paragraf yaz
- Başlıklar büyük harfle

RAPOR:"""

        try:
            # Groq API çağrısı
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 2500,
                "top_p": 0.9
            }
            
            logger.info("🌐 Calling Groq API...")
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code != 200:
                logger.error(f"❌ Groq error: {response.status_code} - {response.text}")
                raise Exception(f"Groq API error: {response.status_code}")
            
            result = response.json()
            
            if "choices" in result and len(result["choices"]) > 0:
                report = result["choices"][0]["message"]["content"]
                logger.info(f"✅ Report generated ({len(report)} characters)")
                return report
            else:
                raise Exception("Invalid Groq response format")
                
        except Exception as e:
            logger.error(f"❌ [{self.name}] Error: {e}")
            raise
    
    def generate_graph_analysis(self, graph_type: str, analysis_data: Dict) -> str:
        """
        Timeline veya Profile grafiği için detaylı analiz yaz
        
        Args:
            graph_type: "timeline" veya "profile"
            analysis_data: Analiz verisi
        """
        logger.info(f"📊 [{self.name}] Generating {graph_type} analysis...")
        
        if not self.api_key:
            return "Grafik analizi için Groq API key gerekli."
        
        snow_types = analysis_data.get("snow_types", {})
        risk_level = analysis_data.get("risk_level", "")
        
        if graph_type == "timeline":
            prompt = f"""Timeline grafiğini analiz et (kar örtüsü evrimi).

Risk Seviyesi: {risk_level}
Kar Tipleri: {snow_types}

2-3 paragraf TÜRKÇE akademik analiz yaz:
- Zaman içinde kar örtüsünün değişimi
- Kritik dönemler
- Mevsimsel etkiler

Formal akademik ton, bilimsel terminoloji."""

        else:  # profile
            prompt = f"""Profile grafiğini analiz et (dikey kar katmanları).

Risk Seviyesi: {risk_level}
Kar Tipleri: {snow_types}

2-3 paragraf TÜRKÇE akademik analiz yaz:
- Dikey yapı özellikleri
- Zayıf tabakalar
- Mekanik stabilite

Formal akademik ton, bilimsel terminoloji."""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 800,
                "top_p": 0.9
            }
            
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=45
            )
            
            if response.status_code == 200:
                result = response.json()
                if "choices" in result and len(result["choices"]) > 0:
                    analysis = result["choices"][0]["message"]["content"]
                    logger.info(f"✅ {graph_type} analysis generated")
                    return analysis
            
            return f"{graph_type.title()} grafiği analiz edilmektedir..."
            
        except Exception as e:
            logger.error(f"❌ Graph analysis error: {e}")
            return f"{graph_type.title()} grafiği için detaylı analiz."