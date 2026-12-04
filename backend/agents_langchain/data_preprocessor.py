"""
Data Preprocessor - Agent'lara zengin veri hazırlar
GÜNCELLEME: critical_days'e worst_hour S/M bileşenleri eklendi
"""

import pandas as pd
from typing import List, Dict, Any
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

GRAIN_MAP = {
    '110': 'PP (Taze Kar)', '200': 'DF (Parçalanmış)',
    '300': 'RG (Yuvarlak)',  '400': 'FC (Faceted)',
    '410': 'FC (Faceted)',   '490': 'FC/DH (Faceted→Hoar)',
    '500': 'DH (Depth Hoar)','510': 'DH (Depth Hoar)',
    '600': 'SH (Surface Hoar)', '700': 'MF (Erime)',
    '770': 'MF/MFCR (Erime-Donma)', '800': 'IF (Buz)',
}

def _grain_label(raw):
    if raw is None: return 'Bilinmiyor'
    g = str(int(float(raw))) if isinstance(raw, (int, float)) else str(raw).strip()
    for k, v in GRAIN_MAP.items():
        if g.startswith(k[:3]):
            return f'{v} ({g})'
    return f'Tip {g}'


class DataPreprocessor:

    @staticmethod
    def prepare_enriched_context(
        risk_data: List[Dict],
        pro_data: List[Dict],
        risk_summary: Dict
    ) -> Dict[str, Any]:

        logger.info("🔄 Preprocessing data for agents...")

        # ── 1. GÜNLÜK AGGREGATION ──────────────────────────────
        daily = defaultdict(lambda: {
            'timestamps': [], 'risk_scores': [],
            'temperatures': [], 'wind_speeds': [],
            'precipitations': [], 'S_scores': [], 'M_scores': [],
            'all_hours': []          # ← tüm saat kayıtları
        })

        for d in risk_data:
            day = d['timestamp'][:10]
            daily[day]['timestamps'].append(d['timestamp'])
            daily[day]['risk_scores'].append(d.get('risk_score_v3_0_100', 0))
            daily[day]['temperatures'].append(d.get('temperature', 0))
            daily[day]['wind_speeds'].append(d.get('wind_speed', 0))
            daily[day]['precipitations'].append(d.get('hs_change_24h', 0))
            daily[day]['S_scores'].append(d.get('S_snowpack_instability_v3', 0))
            daily[day]['M_scores'].append(d.get('M_meteo_trigger_v3', 0))
            daily[day]['all_hours'].append(d)   # ← ham kayıt sakla

        # Aggregation
        daily_aggregated = {}
        for day, data in daily.items():
            daily_aggregated[day] = {
                'date': day,
                'risk_max':  max(data['risk_scores']),
                'risk_avg':  sum(data['risk_scores']) / len(data['risk_scores']),
                'risk_p95':  sorted(data['risk_scores'])[int(len(data['risk_scores'])*0.95)],
                'temp_min':  min(data['temperatures']),
                'temp_max':  max(data['temperatures']),
                'temp_avg':  sum(data['temperatures']) / len(data['temperatures']),
                'wind_max':  max(data['wind_speeds']),
                'wind_avg':  sum(data['wind_speeds']) / len(data['wind_speeds']),
                'precip_total': sum(data['precipitations']),
                'precip_max_hourly': max(data['precipitations']),
                'S_max': max(data['S_scores']),
                'S_avg': sum(data['S_scores']) / len(data['S_scores']),
                'M_max': max(data['M_scores']),
                'M_avg': sum(data['M_scores']) / len(data['M_scores']),
                'high_risk_hours': sum(1 for r in data['risk_scores'] if r >= 70),
                'all_hours': data['all_hours'],   # ← saklıyoruz
                'hourly_data': [
                    {'timestamp': ts, 'risk': r, 'temp': t, 'wind': w, 'precip': p}
                    for ts, r, t, w, p in zip(
                        data['timestamps'], data['risk_scores'],
                        data['temperatures'], data['wind_speeds'],
                        data['precipitations'])
                ]
            }

        # ── 2. KRİTİK GÜNLER ──────────────────────────────────
        critical_days = []
        for day, stats in daily_aggregated.items():
            if stats['risk_max'] >= 70 and stats['high_risk_hours'] >= 2:

                # En yüksek riskli saati bul
                worst = max(stats['all_hours'],
                            key=lambda h: h.get('risk_score_v3_0_100', 0))

                ts = worst.get('timestamp', '')
                time_str = ts[11:16] if len(ts) > 10 else ''

                # S bileşenleri — önce worst_hour, yoksa sıfır
                def fv(key, default=0.0):
                    v = worst.get(key)
                    try: return round(float(v), 3) if v is not None else default
                    except: return default

                loading  = fv('loading_snow_v3')
                wind_slab= fv('wind_slab_v3')
                warming  = fv('warming_rain_v3')
                rapid    = fv('rapid_loading_v3')
                S_val    = fv('S_snowpack_instability_v3')
                M_val    = fv('M_meteo_trigger_v3')

                # Dominant M faktörü
                m_map = {
                    'loading':       (loading,   0.40),
                    'wind_slab':     (wind_slab, 0.30),
                    'warming':       (warming,   0.60),
                    'rapid_loading': (rapid,     0.35),
                }
                dom = max(m_map.items(), key=lambda x: x[1][0]*x[1][1])

                critical_days.append({
                    # Kimlik
                    'date':      day,
                    'timestamp': ts,
                    'time':      time_str,

                    # Risk
                    'risk_max':        round(stats['risk_max'], 1),
                    'risk_avg':        round(stats['risk_avg'], 1),
                    'high_risk_hours': stats['high_risk_hours'],

                    # S bileşenleri
                    'S_score': S_val,
                    'weak_layer_present':   bool(worst.get('slab_present') or fv('weak_layer_depth_cm') > 0),
                    'weak_layer_depth_cm':  fv('weak_layer_depth_cm'),
                    'weak_layer_grain_type': _grain_label(worst.get('weak_layer_grain_type')),
                    'slab_present':         bool(worst.get('slab_present', False)),
                    'slab_thickness_cm':    fv('slab_thickness_cm'),
                    'slab_hardness_avg':    fv('slab_hardness_avg'),
                    'has_problem':          bool(worst.get('has_problem', False)),

                    # M bileşenleri
                    'M_score':          M_val,
                    'loading_snow_v3':  loading,
                    'wind_slab_v3':     wind_slab,
                    'warming_rain_v3':  warming,
                    'rapid_loading_v3': rapid,
                    'dominant_M_factor': dom[0],

                    # ── HAM METEOROLOJİ (LLM fiziksel yorum için) ──
                    'raw_snow_24h_cm':     fv('hs_change_24h'),
                    'raw_snow_3h_cm':      fv('hs_change_3h'),
                    'raw_snow_6h_cm':      fv('hs_change_6h'),
                    'raw_temperature_c':   round(float(worst.get('temperature', 0) or 0), 1),
                    'raw_temp_change_24h': fv('temp_change_24h_c'),
                    'raw_wind_speed_ms':   round(float(worst.get('wind_speed', 0) or 0), 1),
                    'raw_precip_24h_mm':   fv('precip_24h_mm'),
                    'raw_hs_cm':           fv('hs_cm'),
                    'core_SM':             fv('core_SM'),
                    'M_effective':         fv('M_effective_v3'),

                    # Meteoroloji özeti
                    'temp_min':  round(stats['temp_min'], 1),
                    'temp_max':  round(stats['temp_max'], 1),
                    'wind_max':  round(stats['wind_max'], 1),
                    'precip_total': round(stats['precip_total'], 1),

                    # Eski alanlar (agent'lar kullanıyor)
                    **{k: stats[k] for k in
                       ('S_max','S_avg','M_max','M_avg',
                        'hourly_data','risk_p95')},
                })

        critical_days.sort(key=lambda x: x['risk_max'], reverse=True)
        logger.info(f"✅ Found {len(critical_days)} critical days")

        # ── 3. PRO DATA MAP ────────────────────────────────────
        pro_data_map = {}
        for p in pro_data:
            day = p['timestamp'][:10]
            if day not in pro_data_map:
                pro_data_map[day] = []
            pro_data_map[day].append({
                'timestamp':            p['timestamp'],
                'slab_present':         p.get('slab_present', False),
                'weak_layer_depth_cm':  p.get('weak_layer_depth_cm'),
                'weak_layer_grain_type':p.get('weak_layer_grain_type'),
                'slab_thickness_cm':    p.get('slab_thickness_cm'),
                'slab_hardness_avg':    p.get('slab_hardness_avg'),
                'layers':               p.get('layers', [])
            })

        # critical_days'e pro_data'dan eksik S alanlarını tamamla
        for cd in critical_days:
            day = cd['date']
            if day in pro_data_map:
                pro = pro_data_map[day][0]   # ilk kayıt yeterli
                if cd['weak_layer_depth_cm'] == 0 and pro.get('weak_layer_depth_cm'):
                    try: cd['weak_layer_depth_cm'] = round(float(pro['weak_layer_depth_cm']), 1)
                    except: pass
                if cd['weak_layer_grain_type'] == 'Bilinmiyor' and pro.get('weak_layer_grain_type'):
                    cd['weak_layer_grain_type'] = _grain_label(pro['weak_layer_grain_type'])
                if cd['slab_thickness_cm'] == 0 and pro.get('slab_thickness_cm'):
                    try: cd['slab_thickness_cm'] = round(float(pro['slab_thickness_cm']), 1)
                    except: pass
                if cd['slab_hardness_avg'] == 0 and pro.get('slab_hardness_avg'):
                    try: cd['slab_hardness_avg'] = round(float(pro['slab_hardness_avg']), 2)
                    except: pass
                if not cd['slab_present'] and pro.get('slab_present'):
                    cd['slab_present'] = bool(pro['slab_present'])
                if not cd['weak_layer_present'] and cd['weak_layer_depth_cm'] > 0:
                    cd['weak_layer_present'] = True

        logger.info(f"✅ PRO data mapped for {len(pro_data_map)} days")

        # ── 4. İSTATİSTİKLER ──────────────────────────────────
        all_risks = [s['risk_max'] for s in daily_aggregated.values()]
        statistics = {
            'total_days':          len(daily_aggregated),
            'critical_days_count': len(critical_days),
            'risk_avg_overall':    sum(all_risks)/len(all_risks),
            'risk_max_overall':    max(all_risks),
            'risk_min_overall':    min(all_risks),
            'days_above_70':       sum(1 for r in all_risks if r >= 70),
            'days_above_60':       sum(1 for r in all_risks if r >= 60),
            'days_above_40':       sum(1 for r in all_risks if r >= 40),
        }

        return {
            'daily_aggregated': daily_aggregated,
            'critical_days':    critical_days,
            'pro_data_map':     pro_data_map,
            'statistics':       statistics,
            'raw_risk_data':    risk_data,
            'raw_pro_data':     pro_data,
        }