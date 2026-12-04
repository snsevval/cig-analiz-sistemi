"""
Risk Assessment Agent - Algoritma fiziğini bilen derin analiz
MeteoSens V3.1 algoritmasını tam olarak öğrenmiş LLM yorumu
"""

import logging
from typing import Dict, List, Any
from langchain_core.prompts import ChatPromptTemplate
import json
import re

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# ALGORİTMA BİLGİSİ — System prompt'a gömülü, değişmez
# ─────────────────────────────────────────────────────────────────────────────
ALGORITHM_KNOWLEDGE = """
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MeteoSens V3.1 — ALGORITMA FİZİĞİ (Yorumlar için referans al)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TEMEL FORMÜL:
  R = core_SM × 100
  • has_problem=True  → core_SM = 1 - (1-S) × (1-M)   [Noisy-OR]
  • has_problem=False → core_SM = S + M×0.15            [M etkisi %85 azalır]

════════════════════════════════════════════════════════════════
S: KAR ÖRTÜSÜ YAPISI (Snowpack Structure)  [0-1]
════════════════════════════════════════════════════════════════

ZAYIF KRİSTAL TİPLERİ (Weak Layer için gerekli):
  • FC  (4xx) — Faceted Crystals: Düşük sıcaklık gradyantiyle oluşan köşeli
                kristaller. Birbirine tutunma direnci çok zayıf. Kayma yüzeyi
                olarak ideal.
  • DH  (5xx) — Depth Hoar: Tabla kristalleri. Kar tabanında oluşur.
                FC'nin ileri evresi. En tehlikeli kristal tipi — neredeyse
                sıfır kohezyon, çöküş riski yüksek.
  • SH  (6xx) — Surface Hoar: Yüzey kırağısı. Soğuk gecelerde yüzeyde oluşur,
                sonraki kar yağışıyla gömülür. İnce ama yıkıcı kayma düzlemi.

GÜVENLİ KRİSTAL TİPLERİ:
  • PP  (1xx) — Taze kar kristalleri
  • DF  (2xx) — Parçalanmış, bağlanmaya başlayan kar
  • RG  (3xx) — Yuvarlak taneler (sinterleme tamamlanmış, stabil)
  • MFCR(7xx) — Erime-donma kabuğu (sert, bağlayıcı katman)

HARDNESS GATE (P-K Kontrolü):
  • Negatif skala: slab_hardness_avg ≤ -4.0 → P-K seviyesi, SERT → has_slab=True
  • -3.0 gibi değerler → yumuşak → has_slab=False, slab var sayılmaz!
  • Slab olmadan has_problem=False → M etkisi %85 azalır

THICKNESS BELL CURVE (Kritik kalınlık):
  • < 15 cm   → Çok ince, kırılacak kütle yok (lineer artış, risk düşük)
  • 15-30 cm  → KRİTİK ARALIK — Bell curve tepesi, maksimum risk!
  • 30-50 cm  → Konsolidasyon başlıyor, risk azalıyor
  • > 50 cm   → Kalın, stabilize, risk düşük

WEAK LAYER DERİNLİĞİ:
  • < 80 cm   → Yüzeye yakın, hassas konum — küçük tetikleyici yeter
  • 80-150 cm → Orta derinlik
  • > 150 cm  → Derin, üstündeki yük büyük, büyük tetikleyici gerekir

S SKOR MANTĞI:
  • has_weak=False → S = 0.05
  • has_weak=True, has_slab=False → S = 0.60 × weak_score  (max ~0.42)
  • has_weak=True, has_slab=True  → S = 1-(1-weak_score)×(1-slab_score)  [Noisy-OR]
  • weak_score: derinliğe göre 0.25-0.70 arası

════════════════════════════════════════════════════════════════
M: METEOROLOJİK TETİKLEYİCİLER  [0-1]
════════════════════════════════════════════════════════════════

AĞIRLIKLAR:
  w_loading=0.40 | w_wind=0.30 | w_warming=0.60 | w_rapid=0.35

COMPONENT 1 — LOADING SNOW (24h Kar Yüklemesi):
  Sigmoid eşiği: 3 cm  |  k=1.5
  • 3 cm altı   → neredeyse sıfır etki
  • 10 cm       → ~0.87 skor (yüksek)
  • 20+ cm      → maksimuma yakın
  Fizik: Zayıf tabakanın üzerine ani yük → taşıma kapasitesi aşılabilir

COMPONENT 2 — WIND SLAB:
  wind_comp = sigmoid(wind_speed, thr=6.0m/s, k=0.8)
  snow_comp = sigmoid(snow24h, thr=1.0cm, k=1.0)
  windslab = wind_comp × snow_comp  [ÇARPIM — ikisi de gerekli!]
  • Rüzgar var ama kar yok → 0  (taşınacak kar yok)
  • Kar var ama rüzgar yok → 0  (kar taşınmaz)
  • Her ikisi eşik üstü    → Yüksek risk, lokal heterojen slab oluşur

COMPONENT 3 — WARMING / RAIN (3-Gate Sistem):
  Gate 1: precip_24h_mm ≥ 0.5 mm (yağış var mı?)
  Gate 2: temp_change_24h > 0°C  (ısınıyor mu?)
  Gate 3: temperature ≥ -0.5°C   (sıcaklık yeterli mi?)
  warmingrain = gate1 × gate2_signal × gate3
  [ÜÇ KAPININ HEPSİ AÇIK olmalı!]
  Ağırlık 0.60 — EN YÜKSEK AĞIRLIK (ıslak kar kritik!)
  Fizik: Su infiltrasyonu bağları çözer, kar ağırlaşır, sürtünme azalır

COMPONENT 4 — RAPID LOADING × TEMPERATURE:
  rapid_factor: snow_3h > 15cm → 1.0 | >10cm → 0.7 | snow_6h >20cm → 0.5
  temp_factor:  >-2°C → 1.0 | >-4°C → 0.7 | >-6°C → 0.4 | ≤-6°C → 0.2
  rapidloading = rapid_factor × temp_factor
  KRİTİK: Hızlı yükleme TEK BAŞINA yetmez — sıcaklık belirleyici!
  • Islak kar (>-2°C) + hızlı → ağır, hızlı ezer → ÇOK TEHLİKELİ
  • Kuru kar (<-5°C) + hızlı → hafif, yavaş sıkışır → stabilizasyon şansı

SYNERGY BONUSLARI:
  • Loading × Wind: 0.15 katsayı (iki yükleme kaynağı)
  • Warming × (Loading+Wind)/2: 0.20 katsayı (ıslak kar + yük)
  • Warming × Rapid: 0.15 katsayı (ıslak + hızlı = en tehlikeli kombinasyon!)

M FİNAL — NOISY-OR:
  M = 1-(1-w_load×load)(1-w_wind×wind)(1-w_warm×warm)(1-w_rapid×rapid) + synergy

════════════════════════════════════════════════════════════════
KRİTİK EŞİKLER ÖZET
════════════════════════════════════════════════════════════════
  Kar yüklemesi eşiği  : 3 cm/24h
  Rüzgar eşiği         : 6.0 m/s
  Sıcaklık kapısı      : ≥ -0.5°C (warming için)
  Hızlı yükleme 3h     : 10 cm  (0.7) / 15 cm (1.0)
  Slab kritik kalınlık : 15-30 cm (bell curve peak)
  Hardness P-K eşiği   : ≤ -4.0 (negatif skala)
  Weak layer hassas dep: < 80 cm
"""

SYSTEM_PROMPT = f"""Sen MeteoSens V3.1 çığ risk algoritmasını bilen bir kar bilimcisin (nivolog).
Aşağıdaki algoritma bilgisini ezberledin ve yorumlarında bu fiziği kullanıyorsun.

{ALGORITHM_KNOWLEDGE}

YORUM KURALLARI:
1. PARAMETRE DİLİ DEĞİL, FİZİKSEL GERÇEKLIK DİLİ kullan:
   ❌ "Loading skoru 1.000, warming_rain skoru 0.849"
   ✅ "24 saatte 21.4 cm kar yağdı (normalin 7 katı), sıcaklık -0.3°C'ye yükseldi, 54.7mm sıcak yağış geldi"

2. Her parametreyi FİZİKSEL OLAY olarak açıkla:
   - Loading → "X cm kar ani yük oluşturdu"
   - Warming → "Sıcaklık yükseldi, kar ıslandı, bağlar zayıfladı"
   - Wind Slab → "Rüzgar karı taşıdı, lokal yoğunlaşma yarattı"
   - Rapid → "3 saatte X cm hızlı birikim, stabilizasyon zamanı kalmadı"

3. FİZİKSEL MEKANİZMA — HER GÜN BENZERSIZ:
   ❌ ŞABLON YASAK: "Snowpack hazırlandı, tetikleyici devreye girdi, slab kayabilir"
   ✅ O GÜNÜN ÖYKÜSÜ: Zayıf tabaka nasıl oluştu, hangi olay tetikledi, zincir nasıl gelişti
   
   Örnek: "450 cm derinlikte FC tabakası günlerdir gömülü bekliyordu. 5 Şubat'ta sıcaklık 
   -0.3°C'ye yükseldi, 54.7mm sıcak yağmur geldi. Su infiltrasyonu 15.2 cm'lik sert slabı 
   ağırlaştırdı ve alt FC tabakasının kohezyon direncini çözdü."

4. Eşiklerle SOMUT karşılaştır — "X normalin Y katı" gibi
5. has_problem kararının FİZİKSEL anlamını açıkla
6. Grain type'ın FİZİKSEL özelliklerini anlat — "köşeli, kohezyon zayıf" gibi
7. Synergy varsa FİZİKSEL kombinasyonu açıkla — "ıslak + hızlı = felaket çünkü..."

YASAKLAR:
- Parametre adları kullanma: "loading", "warming_rain" gibi — bunları fiziksel olaylara çevir
- Kod terimleri YASAK: "has_problem", "has_slab", "core_SM", "S_score" gibi teknik değişken isimleri kullanma
  ✅ Doğru: "Zayıf tabaka ve sert slab birlikte mevcut, yapı çığa hazır"
  ❌ Yanlış: "has_problem=True, has_slab=True"
- Şablon cümleler: her gün aynı yapı kullanma
- "Ne yapmalı", "öneri", "tahliye" gibi operasyonel yönlendirme
- Belirsiz genel cümleler: "risk yüksek", "dikkat edilmeli"

ÇIKTI: SADECE JSON, başka hiçbir şey yazma.
"""

HUMAN_TEMPLATE = """KRİTİK GÜN FİZİKSEL ANALİZİ

İstasyon : {station_name}
Dönem    : {total_days} gün analiz edildi, {critical_days_count} kritik gün tespit edildi

═══════════════════════════════════════════════════════════════
KRİTİK GÜNLER — TÜM VERİ:
═══════════════════════════════════════════════════════════════

{critical_days_formatted}

═══════════════════════════════════════════════════════════════

Her kritik gün için aşağıdaki JSON yapısını üret:

{{
  "high_risk_days": [
    {{
      "date": "YYYY-MM-DD",
      "risk_score": <float 0-10>,

      "snowpack_analysis": "<Kar örtüsü yapısı: Zayıf tabaka var mı (grain type ve fiziği), derinlik kaç cm, slab var mı (kalınlık bell curve'de nerede: 15-30cm kritik), slab yeterince sert mi (P-K seviyesi), S skoru nasıl oluştu. KULLANICI DOSTU DİL: 'zayıf tabaka mevcut/yok', 'slab kalın/ince/kritik aralıkta', 'sert/yumuşak'. Kod terimleri YASAK. 3-4 cümle.>",

      "meteo_analysis": "<FİZİKSEL OLAY DİLİ KULLAN — parametre adları değil:
      • 24h kar yüklemesi: 'X cm kar yağdı (normalin Y katı), zayıf tabakanın üzerine Z kg/m² ek yük bindirdi'
      • Rüzgar + kar: 'X m/s rüzgar karı taşıdı, lokal birikim yarattı, heterojen slab oluştu'
      • Isınma + yağış: 'Sıcaklık X°C'ye yükseldi (+Y°C ısınma), Z mm sıcak yağış geldi, kar ıslandı, bağlar zayıfladı'
      • Hızlı yükleme: 'X saatte Y cm hızlı birikim, sıcaklık Z°C, stabilizasyon zamanı kalmadı / kuru kar yavaş sıkıştı'
      Dominant olayı AÇIKLA (neden en etkili). Synergy varsa FİZİKSEL kombinasyonu söyle. 4-5 cümle.>",

      "interaction_chain": "<YAPISI HAZIR MI? — Zayıf tabaka + sert slab BİRLİKTE varsa (çığ için gerekli yapı tamam), formül Noisy-OR kullanır, S ve M bağımsız risk kaynağı olarak birleşir. Eğer biri eksikse (slab yumuşak veya yok), meteoroloji tek başına yetmez, etkisi %85 azalır. Sayısal hesap göster: 1-(1-S)×(1-M) = X.XXX veya S+M×0.15 = X.XXX. 2-3 cümle.>",

      "risk_mechanism": "<O GÜNÜN BENZERSIZ ÇIĞ SENARYOSU — ŞABLON YASAK!
      Örnek kalite: '450 cm derinlikte FC zayıf tabakası günlerdir gömülü bekliyordu. 5 Şubat'ta sıcaklık -0.3°C'ye yükseldi, 54.7mm sıcak yağmur geldi. Su infiltrasyonu 15.2 cm'lik sert slabı ağırlaştırdı ve alt FC tabakasının kohezyon direncini çözdü. Islak slab kayma düzlemi boyunca ayrışarak çığı başlattı.'
      Kronolojik zincir: Hazırlık → Tetikleyici → Stres → Kırılma. O günün ÖZELLİKLERİNİ kullan. 3-4 cümle.>"
    }}
  ],
  "overall_assessment": "<Tüm analiz döneminin genel değerlendirmesi, dominant risk paterni, 3-4 cümle.>",
  "most_critical_day": "YYYY-MM-DD",
  "summary": "<2-3 cümle özet.>"
}}

SADECE JSON döndür."""


class RiskAssessmentAgent:

    def __init__(self, llm):
        self.llm = llm
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human",  HUMAN_TEMPLATE),
        ])

    # ──────────────────────────────────────────────────────────────
    # YARDIMCILAR
    # ──────────────────────────────────────────────────────────────

    def _extract_json(self, content: str) -> dict:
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
                "high_risk_days": [],
                "overall_assessment": f"Parse hatası: {str(e)}",
                "most_critical_day": None,
                "summary": "Analiz tamamlanamadı"
            }

    def _format_day_for_llm(self, day: Dict) -> str:
        """
        Bir kritik günü LLM'in anlayacağı zengin metin formatına çevir.
        Ham değerler + algoritmik bağlam yan yana.
        """
        date      = day.get('date', '?')
        risk_max  = day.get('risk_max', 0)
        S         = day.get('S_score', 0)
        M         = day.get('M_score', 0)
        core_SM   = day.get('core_SM', 0)
        has_prob  = day.get('has_problem', False)

        # Snowpack
        wl_depth  = day.get('weak_layer_depth_cm', 0)
        wl_grain  = day.get('weak_layer_grain_type', 'Bilinmiyor')
        sl_thick  = day.get('slab_thickness_cm', 0)
        sl_hard   = day.get('slab_hardness_avg', 0)
        has_slab  = day.get('slab_present', False)

        # Thickness bell curve yorumu
        if sl_thick < 15:
            thick_comment = "çok ince — bell curve'ün altında, düşük risk bölgesi"
        elif sl_thick <= 30:
            thick_comment = "KRİTİK ARALIK (15-30cm) — bell curve TEPESI, maksimum risk!"
        elif sl_thick <= 50:
            thick_comment = "konsolidasyon başlıyor — bell curve'den iniyor"
        else:
            thick_comment = "kalın slab — stabilize, bell curve'ün altında"

        # Hardness gate yorumu
        if sl_hard <= -4.0:
            hard_comment = f"P-K eşiği geçildi ({sl_hard}) → has_slab=True, sert ve kırılabilir"
        elif sl_hard == 0:
            hard_comment = "slab yok veya ölçüm yok"
        else:
            hard_comment = f"YUMUŞAK ({sl_hard} > -4.0) → hardness gate KAPALI → has_slab=False!"

        # M bileşenleri
        loading  = day.get('loading_snow_v3', 0)
        wind     = day.get('wind_slab_v3', 0)
        warming  = day.get('warming_rain_v3', 0)
        rapid    = day.get('rapid_loading_v3', 0)
        dom      = day.get('dominant_M_factor', '?')

        # Ham meteoroloji
        snow24   = day.get('raw_snow_24h_cm', 0)
        snow3h   = day.get('raw_snow_3h_cm', 0)
        snow6h   = day.get('raw_snow_6h_cm', 0)
        temp     = day.get('raw_temperature_c', 0)
        dt24     = day.get('raw_temp_change_24h', 0)
        wspeed   = day.get('raw_wind_speed_ms', 0)
        precip   = day.get('raw_precip_24h_mm', 0)
        M_eff    = day.get('M_effective', M)

        # Loading eşik karşılaştırması
        loading_x = f"{snow24/3:.1f}x eşik" if snow24 > 0 else "eşik altı"

        # Noisy-OR hesabı
        if has_prob and S > 0 and M > 0:
            noisy_or = 1 - (1 - S) * (1 - M)
            formula  = f"1-(1-{S:.3f})×(1-{M:.3f}) = {noisy_or:.3f}"
        else:
            formula  = f"{S:.3f} + {M_eff:.3f} = {S + M_eff:.3f} (basit toplam, M×0.15)"

        return f"""
┌─ {date}  |  Risk: {risk_max:.1f}/100  |  S={S:.3f}  M={M:.3f}  core_SM={core_SM:.3f}
│
│  KAR ÖRTÜSÜ (S = {S:.3f}):
│    Weak Layer : {wl_grain}  |  derinlik={wl_depth:.1f} cm
│    Slab       : {'MEVCUT' if has_slab else 'YOK'}  |  kalınlık={sl_thick:.1f} cm [{thick_comment}]
│    Hardness   : {hard_comment}
│    has_problem: {has_prob}  →  {'Noisy-OR aktif, M tam etkili' if has_prob else 'M etkisi %85 azaldı!'}
│
│  METEOROLOJİ (M = {M:.3f}):
│    Loading    : skor={loading:.3f} (w=0.40)  ←  24h kar={snow24:.1f}cm [{loading_x}]
│    Wind Slab  : skor={wind:.3f} (w=0.30)  ←  rüzgar={wspeed:.1f}m/s
│    Warming    : skor={warming:.3f} (w=0.60)  ←  sıcaklık={temp:.1f}°C, dT24={dt24:+.1f}°C, yağış={precip:.1f}mm
│    Rapid Load : skor={rapid:.3f} (w=0.35)  ←  3h={snow3h:.1f}cm, 6h={snow6h:.1f}cm, sıcaklık={temp:.1f}°C
│    Dominant   : {dom}  (skor×ağırlık en yüksek)
│
│  BİRLEŞİM:
│    Formül     : {formula}
│    Final risk : {risk_max:.1f}/100
└──────────────────────────────────────────────────
"""

    def _merge_all_data(
        self,
        critical_days: List[Dict],
        meteorology_per_day: List[Dict],
        snowpack_per_day: List[Dict]
    ) -> List[Dict]:
        """Diğer agentların çıktılarını critical_days'e ekle (geriye dönük uyumluluk)."""
        meteo_by_date = {item['date']: item for item in meteorology_per_day}
        snow_by_date  = {item['date']: item for item in snowpack_per_day}

        merged = []
        for day in critical_days:
            date = day['date']
            merged_day = dict(day)  # tüm critical_day alanlarını koru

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

    def _enrich_high_risk_days(
        self,
        llm_days: List[Dict],
        critical_days: List[Dict]
    ) -> List[Dict]:
        """LLM yorumlarına ham S/M verilerini ekle (PDF tabloları için)."""
        cd_by_date = {cd['date']: cd for cd in critical_days}
        enriched = []

        for llm_day in llm_days:
            date = llm_day.get('date', '')
            cd   = cd_by_date.get(date, {})

            enriched_day = {
                # LLM yorumları (YENİ DÖRT ALAN)
                'date':               date,
                'risk_score':         llm_day.get('risk_score',
                                      cd.get('risk_max', 0) / 10),
                'snowpack_analysis':  llm_day.get('snowpack_analysis', ''),
                'meteo_analysis':     llm_day.get('meteo_analysis', ''),
                'interaction_chain':  llm_day.get('interaction_chain', ''),
                'risk_mechanism':     llm_day.get('risk_mechanism', ''),

                # Geriye dönük uyumluluk (PDF tablolarında kullanılanlar)
                'root_causes':    [],
                'explanation':    llm_day.get('risk_mechanism', ''),
                'recommendation': '',

                # Ham veriler — PDF tabloları için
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

    # ──────────────────────────────────────────────────────────────
    # ANA ANALİZ
    # ──────────────────────────────────────────────────────────────

    def analyze(
        self,
        enriched_context: Dict,
        data_analysis: Dict,
        meteorology: Dict,
        snowpack: Dict
    ) -> Dict[str, Any]:
        try:
            logger.info("⚠️ Risk Assessment: derin fiziksel analiz başlıyor...")

            critical_days = enriched_context.get(
                'critical_days',
                data_analysis.get('critical_days', [])
            )[:3]

            if not critical_days:
                logger.warning("⚠️ Kritik gün yok!")
                return {
                    "high_risk_days": [],
                    "overall_assessment": "Analiz döneminde kritik gün tespit edilmedi.",
                    "most_critical_day": None,
                    "summary": "Risk seviyeleri kabul edilebilir sınırlar içinde."
                }

            logger.info(f"   • {len(critical_days)} kritik gün analiz ediliyor...")

            # Diğer agentların verisini birleştir
            meteorology_per_day = meteorology.get('per_day_analysis', [])
            snowpack_per_day    = snowpack.get('per_day_analysis', [])
            merged_data = self._merge_all_data(
                critical_days, meteorology_per_day, snowpack_per_day)

            # Her günü zengin formatta hazırla
            formatted_days = "\n".join(
                self._format_day_for_llm(day) for day in merged_data
            )

            # LLM çağrısı
            messages = self.prompt.format_messages(
                station_name=enriched_context.get('station_name', ''),
                total_days=enriched_context['statistics']['total_days'],
                critical_days_count=len(critical_days),
                critical_days_formatted=formatted_days,
            )

            logger.info("   • LLM çağrısı yapılıyor (derin analiz)...")
            result   = self.llm.invoke(messages)
            analysis = self._extract_json(result.content)
            logger.info("   ✅ LLM analizi tamamlandı")

            llm_days = analysis.get('high_risk_days', [])
            if not isinstance(llm_days, list):
                llm_days = []

            # Ham S/M verilerini geri ekle
            high_risk_days = self._enrich_high_risk_days(llm_days, critical_days)

            # Fallback
            if not high_risk_days:
                high_risk_days = self._enrich_high_risk_days(
                    [{'date': cd['date'],
                      'risk_score': cd['risk_max'] / 10,
                      'snowpack_analysis': 'LLM yanıt vermedi',
                      'meteo_analysis': '',
                      'interaction_chain': '',
                      'risk_mechanism': ''}
                     for cd in critical_days],
                    critical_days
                )

            most_critical = analysis.get('most_critical_day')
            if not most_critical and high_risk_days:
                most_critical = max(
                    high_risk_days, key=lambda x: x.get('risk_score', 0))['date']

            logger.info(f"   • En kritik gün: {most_critical}")
            logger.info(f"   • Yüksek riskli gün sayısı: {len(high_risk_days)}")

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