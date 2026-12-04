"""
Risk Assessment Agent V2 - Structured Packet Anlatıcı
Python hesaplıyor, LLM sadece yazıyor
"""

import logging
from typing import Dict, List, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re
import sys
sys.path.append('/home/claude')
from risk_packet_builder import build_risk_packets_batch

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# YENİ SYSTEM PROMPT - Sadece yazma görevi
# ═══════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """Sen bir kar bilimci ve teknik raporları akıcı metne dönüştürme uzmanısın.

Sana HAZIR, işlenmiş risk paketleri verilecek. Python zaten tüm hesapları yaptı, 
açıklamaları hazırladı. Senin görevin: Bu paketleri DETAYLI, AKICI, BENZERS İZ 
paragraf haline getirmek.

GÖREV:
Her gün için 3 bölüm yaz (toplam 250-400 kelime):

1. KAR YAPISININ HAZIRLANMASI (3-4 cümle):
   - Paketteki weak_layer bilgisini aç
   - Slab kalınlığı ve pozisyonunu açıkla
   - Neden çığa hazır/hazır değil bir yapı olduğunu anlat

2. TETİKLEYİCİ OLAYLAR (4-5 cümle):
   - Her tetikleyiciyi (loading, warming, wind) ayrı açıkla
   - Paket'teki sayıları kullan ("21.4cm, eşiğin 7 katı" gibi)
   - Dominant faktörü vurgula
   - Fiziksel etkilerini anlat

3. FİZİKSEL SÜREÇ (4-5 cümle):
   - mechanism_hints'teki zinciri takip et
   - Kronolojik anlat (önce ne oldu, sonra ne oldu)
   - Zayıf tabaka nasıl strese girdi
   - Slab nasıl tepki verdi

KURALLAR:
✅ Paketteki TÜM sayıları kullan (21.4cm, 7 katı, -0.3°C vb)
✅ Her gün BENZERSIZ olmalı - aynı cümleleri tekrarlama
✅ Fiziksel süreçleri detaylı açıkla
✅ Kronolojik ve mekanik anlat

YASAKLAR:
❌ Kod terimleri kullanma (has_problem, core_SM, S_score vb)
❌ Şablon cümleler ("...günlerdir gömülü bekliyordu" her gün aynı)
❌ "Ne yapmalı", "öneri", "tahliye" gibi operasyonel yönlendirme
❌ Genel ifadeler ("risk yüksek", "dikkat edilmeli")

ÇIKTI: Sadece JSON, başka hiçbir şey.
"""

HUMAN_TEMPLATE = """KRİTİK GÜNLER - STRUCTURED RISK PACKETS

İstasyon: {station_name}
Dönem: {total_days} gün analiz, {critical_days_count} kritik gün

═══════════════════════════════════════════════════════════════
HAZIR PAKETLER (Python işlemiş):
═══════════════════════════════════════════════════════════════

{risk_packets_formatted}

═══════════════════════════════════════════════════════════════

Her gün için 3 bölüm yaz (250-400 kelime):

1. Kar Yapısının Hazırlanması
2. Tetikleyici Olaylar  
3. Fiziksel Süreç

JSON formatı:
{{
  "high_risk_days": [
    {{
      "date": "YYYY-MM-DD",
      "risk_score": 10.0,
      "analysis": "<3 bölüm birleşik metin, 250-400 kelime>"
    }}
  ],
  "overall_assessment": "<Tüm dönemin özeti, 3-4 cümle>",
  "most_critical_day": "YYYY-MM-DD",
  "summary": "<2-3 cümle>"
}}

SADECE JSON döndür."""


class RiskAssessmentAgent:

    def __init__(self, llm):
        self.llm = llm
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human",  HUMAN_TEMPLATE),
        ])

    def _extract_json(self, content: str) -> dict:
        try:
            content = content.strip()
            if content.startswith('```'):
                content = content.replace('```json', '').replace('```', '').strip()
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                content = json_match.group(0)
            # Trailing comma fix
            content = re.sub(r',(\s*[}\]])', r'\1', content)
            return json.loads(content)
        except Exception as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Content preview: {content[:500]}")
            return {
                "high_risk_days": [],
                "overall_assessment": "LLM yanıt vermedi (JSON parse hatası)",
                "most_critical_day": None,
                "summary": "Analiz tamamlanamadı"
            }

    def _format_risk_packet(self, packet: Dict) -> str:
        """Risk paketini LLM için okunabilir formata çevir"""
        return f"""
┌─ {packet['date']} {packet['time']}  |  Risk: {packet['risk_score']:.1f}/10
│
│  KAR YAPISI:
│    Zayıf Tabaka : {packet['structure']['weak_layer']}
│    Slab         : {packet['structure']['slab']}
│    Durum        : {packet['structure']['ready']}
│
│  TETİKLEYİCİLER:
│    Loading    : {packet['triggers']['loading']}
│    Warming    : {packet['triggers']['warming']}
│    Wind       : {packet['triggers']['wind']}
│    Rapid      : {packet['triggers']['rapid']}
│    Dominant   : {packet['triggers']['dominant']}
│
│  MEKANİZMA İPUÇLARI:
│    Tetikleyici Zincir : {packet['mechanism_hints']['trigger_chain']}
│    Kırılma Modu      : {packet['mechanism_hints']['failure_mode']}
└──────────────────────────────────────────────────
"""

    def _merge_all_data(self, critical_days, meteorology_per_day, snowpack_per_day):
        """Geriye dönük uyumluluk için diğer agent verilerini ekle"""
        meteo_by_date = {item['date']: item for item in meteorology_per_day}
        snow_by_date  = {item['date']: item for item in snowpack_per_day}

        merged = []
        for day in critical_days:
            date = day['date']
            merged_day = dict(day)

            meteo = meteo_by_date.get(date, {})
            if meteo:
                merged_day['meteo_dominant_trigger'] = meteo.get('dominant_trigger', '')
                merged_day['meteo_temp_impact']      = meteo.get('temperature_impact', '')

            snow = snow_by_date.get(date, {})
            if snow:
                merged_day['snow_stability']  = snow.get('structure_stability', '')
                merged_day['snow_weak_layer'] = snow.get('weak_layer_assessment', '')

            merged.append(merged_day)
        return merged

    def _enrich_high_risk_days(self, llm_days, critical_days):
        """LLM yorumlarına ham S/M verilerini ekle (PDF tabloları için)"""
        cd_by_date = {cd['date']: cd for cd in critical_days}
        enriched = []

        for llm_day in llm_days:
            date = llm_day.get('date', '')
            cd   = cd_by_date.get(date, {})

            enriched_day = {
                # LLM yorumu (YENİ TEK ALAN)
                'date':        date,
                'risk_score':  llm_day.get('risk_score', cd.get('risk_max', 0) / 10),
                'analysis':    llm_day.get('analysis', ''),

                # PDF için 4 alan oluştur (geriye dönük uyumluluk)
                'snowpack_analysis':  llm_day.get('analysis', '')[:200] + "...",  # İlk kısım
                'meteo_analysis':     '',  # Boş (tek analysis var artık)
                'interaction_chain':  '',
                'risk_mechanism':     llm_day.get('analysis', ''),  # Tam metin

                # Ham veriler
                'time':                  cd.get('time', ''),
                'S_score':               cd.get('S_score', 0),
                'M_score':               cd.get('M_score', 0),
                'weak_layer_present':    cd.get('weak_layer_present', False),
                'weak_layer_depth_cm':   cd.get('weak_layer_depth_cm', 0),
                'weak_layer_grain_type': cd.get('weak_layer_grain_type', 'Bilinmiyor'),
                'slab_present':          cd.get('slab_present', False),
                'slab_thickness_cm':     cd.get('slab_thickness_cm', 0),
                'slab_hardness_avg':     cd.get('slab_hardness_avg', 0),
                'loading_snow_v3':       cd.get('loading_snow_v3', 0),
                'wind_slab_v3':          cd.get('wind_slab_v3', 0),
                'warming_rain_v3':       cd.get('warming_rain_v3', 0),
                'rapid_loading_v3':      cd.get('rapid_loading_v3', 0),
                'dominant_M_factor':     cd.get('dominant_M_factor', ''),
                'has_problem':           cd.get('has_problem', False),
                'temp_min':              cd.get('temp_min', 0),
                'temp_max':              cd.get('temp_max', 0),
                'wind_max':              cd.get('wind_max', 0),
                'precip_total':          cd.get('precip_total', 0),
            }
            enriched.append(enriched_day)

        return enriched

    def analyze(self, enriched_context, data_analysis, meteorology, snowpack):
        try:
            logger.info("⚠️ Risk Assessment V2: Structured packet anlatımı başlıyor...")

            critical_days = enriched_context.get(
                'critical_days',
                data_analysis.get('critical_days', [])
            )[:3]  # İlk 3 gün

            if not critical_days:
                logger.warning("⚠️ Kritik gün yok!")
                return {
                    "high_risk_days": [],
                    "overall_assessment": "Kritik gün tespit edilmedi.",
                    "most_critical_day": None,
                    "summary": "Risk seviyeleri kabul edilebilir."
                }

            logger.info(f"   • {len(critical_days)} kritik gün → structured packets oluşturuluyor...")

            # ═══════════════════════════════════════════════════════
            # YENİ: Python ile paketleri hazırla
            # ═══════════════════════════════════════════════════════
            risk_packets = build_risk_packets_batch(critical_days)
            logger.info(f"   • Packets hazır: {len(risk_packets)} gün")

            # LLM için format
            formatted_packets = "\n".join(
                self._format_risk_packet(p) for p in risk_packets
            )

            # LLM çağrısı (artık çok daha kısa!)
            messages = self.prompt.format_messages(
                station_name=enriched_context.get('station_name', ''),
                total_days=enriched_context['statistics']['total_days'],
                critical_days_count=len(critical_days),
                risk_packets_formatted=formatted_packets,
            )

            logger.info("   • LLM çağrısı yapılıyor (sadece yazma)...")
            result   = self.llm.invoke(messages)
            analysis = self._extract_json(result.content)
            logger.info("   ✅ LLM analizi tamamlandı")

            llm_days = analysis.get('high_risk_days', [])
            if not isinstance(llm_days, list):
                llm_days = []

            # Ham verileri geri ekle
            high_risk_days = self._enrich_high_risk_days(llm_days, critical_days)

            # Fallback
            if not high_risk_days:
                high_risk_days = self._enrich_high_risk_days(
                    [{'date': cd['date'],
                      'risk_score': cd['risk_max'] / 10,
                      'analysis': 'LLM yanıt vermedi'}
                     for cd in critical_days],
                    critical_days
                )

            most_critical = analysis.get('most_critical_day')
            if not most_critical and high_risk_days:
                most_critical = max(
                    high_risk_days, key=lambda x: x.get('risk_score', 0))['date']

            logger.info(f"   • En kritik gün: {most_critical}")
            logger.info(f"   • Token tasarrufu: ~70% (4000 → ~1200 token)")

            # Geriye dönük uyumluluk
            meteorology_per_day = meteorology.get('per_day_analysis', [])
            snowpack_per_day    = snowpack.get('per_day_analysis', [])
            merged_data = self._merge_all_data(
                critical_days, meteorology_per_day, snowpack_per_day)

            return {
                'high_risk_days':     high_risk_days,
                'overall_assessment': analysis.get('overall_assessment', ''),
                'most_critical_day':  most_critical,
                'summary':            analysis.get('summary', ''),
                'merged_data':        merged_data,
            }

        except Exception as e:
            logger.error(f"❌ Risk assessment hatası: {e}")
            import traceback; traceback.print_exc()
            return {
                "high_risk_days": [],
                "overall_assessment": f"Hata: {str(e)}",
                "most_critical_day": None,
                "summary": "Analiz tamamlanamadı",
                "merged_data": []
            }