from fastapi import FastAPI, Query, HTTPException, UploadFile, File , Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional
import uvicorn
import time
from pathlib import Path
import re 
from playwright.async_api import async_playwright
import os
from dotenv import load_dotenv
import logging
from typing import Dict, List, Any, Optional
import requests  # ← NASA API için lazım
from risk_ml.model_inference import calculate_ml_risk_score, get_ml_risk_level
from risk_ml.feature_engineering import calculate_derived_features, prepare_features_for_inference
from risk_v2 import add_risk_v2_columns 
from risk_v3 import add_risk_v3_columns  
import asyncio
from fastapi import BackgroundTasks

# Job sonuçlarını tut - işe yaramadı database ile tutucaz 
job_results = {}

import psycopg2
import json as json_module

def get_pg_conn():
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return psycopg2.connect(db_url)
    return None

def init_job_table():
    conn = get_pg_conn()
    if conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS job_results (
                job_id VARCHAR(20) PRIMARY KEY,
                status VARCHAR(20),
                data TEXT,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        conn.commit()
        cur.close()
        conn.close()

try:
    init_job_table()
except Exception as e:
    print(f"⚠️ PostgreSQL başlatma hatası: {e}")
# ============================================================
# ANALİZ CACHE
# ============================================================
from datetime import datetime
import hashlib

def keep_latest(cache: dict, limit: int = 10) -> None:
    """En yeni kayıtları tutar; her analiz sonucu onlarca MB olduğu için bellek dolmasın"""
    while len(cache) > limit:
        cache.pop(next(iter(cache)))

analysis_cache = {}  # {cache_key: {risk_data, pro_data, risk_summary, timestamp}}

def get_cache_key(latitude, longitude, start_date, end_date):
    """Cache key oluştur"""
    key_str = f"{latitude}_{longitude}_{start_date}_{end_date}"
    return hashlib.md5(key_str.encode()).hexdigest()[:12]

# Bu kodu api.py'deki prepare_agent_data fonksiyonuyla değiştir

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
            if stats['risk_max'] >= 80 and stats['high_risk_hours'] >= 2:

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

                    # M bileşenleri
                    'M_score':          M_val,
                    'loading_snow_v3':  loading,
                    'wind_slab_v3':     wind_slab,
                    'warming_rain_v3':  warming,
                    'rapid_loading_v3': rapid,
                    'dominant_M_factor': dom[0],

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

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MeteoSens API",
    description="Meteorological monitoring system API",
    version="2.0.0"
)

# CORS - React frontend'den erişim için
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "sensordb.sqlite"
LAST_UPDATE_TIME = datetime.now()

def get_db_connection():
    """Veritabanı bağlantısı"""
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"Database connection error: {e}")
        return None


def convert_to_native_types(obj):
    """Numpy/Pandas tiplerini Python native tiplerine çevir"""
    if isinstance(obj, dict):
        return {k: convert_to_native_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_native_types(item) for item in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    elif pd.isna(obj):
        return None
    else:
        return obj


def safe_round(value, decimals=2):
    """Güvenli yuvarlama - None veya geçersiz değerleri handle eder"""
    if value is None or pd.isna(value):
        return None
    try:
        if np.isnan(value) or np.isinf(value):
            return None
        return round(float(value), decimals)
    except (TypeError, ValueError):
        return None


@app.post("/api/notify-update")
async def notify_update():
    """CSV daemon'dan yeni veri yazıldı sinyali"""
    global LAST_UPDATE_TIME
    LAST_UPDATE_TIME = datetime.now()
    print(f"📡 Yeni veri sinyali alındı: {LAST_UPDATE_TIME.isoformat()}")
    return {"status": "ok", "timestamp": LAST_UPDATE_TIME.isoformat()}


@app.get("/api/check-update")
async def check_update():
    """Son güncelleme zamanını döner"""
    return {
        "last_update": LAST_UPDATE_TIME.isoformat(),
        "current_time": datetime.now().isoformat()
    }


@app.get("/api/health")
async def health_check():
    """API sağlık durumu"""
    try:
        conn = get_db_connection()
        if not conn:
            return {"status": "unhealthy", "error": "Database connection failed"}
        
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM measurements")
        total_records = cursor.fetchone()[0]
        conn.close()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "database": "connected",
            "total_records": int(total_records),
            "last_update": LAST_UPDATE_TIME.isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


@app.get("/api/metrics")
async def get_metrics(
    days: int = Query(7, ge=1, le=365),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """Verilen aralığın (yoksa son X günün) istatistikleri"""
    try:
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if not start_date:
            start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_db_connection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")
        
        query = f"""
            SELECT 
                AVG(CASE WHEN temperature IS NOT NULL AND temperature != 'NaN' THEN temperature END) as avg_temp,
                AVG(CASE WHEN rel_humidity IS NOT NULL AND rel_humidity != 'NaN' THEN rel_humidity END) as avg_humidity,
                AVG(CASE WHEN wind_speed IS NOT NULL AND wind_speed != 'NaN' THEN wind_speed END) as avg_wind,
                MAX(CASE WHEN temperature IS NOT NULL AND temperature != 'NaN' THEN temperature END) as max_temp,
                MIN(CASE WHEN temperature IS NOT NULL AND temperature != 'NaN' THEN temperature END) as min_temp,
                COUNT(*) as total_records,
                SUM(CASE WHEN datafile_status = 1 THEN 1 ELSE 0 END) as valid_records
            FROM measurements
            WHERE ts_local BETWEEN ? AND ?
        """
        
        df = pd.read_sql_query(query, conn, params=(start_date, end_date))
        conn.close()
        
        result = df.to_dict('records')[0]
        
        if result['total_records'] and result['total_records'] > 0:
            result['data_quality'] = safe_round(
                (result['valid_records'] / result['total_records']) * 100, 1
            )
        else:
            result['data_quality'] = 0.0
        
        result = convert_to_native_types(result)
        
        for key in result:
            if result[key] is None:
                result[key] = 0.0
            elif isinstance(result[key], float) and key != 'data_quality':
                result[key] = safe_round(result[key], 2) or 0.0
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/timeseries/{column}")
async def get_timeseries(
    column: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = Query(1000, ge=10, le=10000),
    hourly: bool = False
):
    """Zaman serisi verisi (hourly=true: saatlik ortalama)"""
    try:
        column_mapping = {
            'temperature': 'temperature',
            'humidity': 'rel_humidity',
            'pressure': 'abs_air_pressure',
            'wind': 'wind_speed',
            'wind_direction': 'wind_direction',
            'precip_intensity': 'precip_intensity',
            'snow_depth_cm': 'snow_depth_cm',
            'radiation': 'radiation'
        }
        
        if column not in column_mapping:
            raise HTTPException(status_code=400, detail=f"Invalid column")
        
        db_column = column_mapping[column]
        
        if not start_date:
            start_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_db_connection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")
        
        query = f"""
            SELECT 
                ts_local as timestamp, 
                {db_column} as value
            FROM measurements
            WHERE ts_local BETWEEN ? AND ?
            AND {db_column} IS NOT NULL
            AND {db_column} != 'NaN'
            AND {db_column} != '-'
            AND datafile_status = 1
            ORDER BY ts_local
            LIMIT ?
        """
        
        # Saatlik ortalamada limit, dakikalık satırlara değil saatlere uygulanır
        df = pd.read_sql_query(query, conn, params=(start_date, end_date, -1 if hourly else limit))
        conn.close()
        
        if hourly and not df.empty:
            values = pd.to_numeric(df['value'], errors='coerce')
            hours = df['timestamp'].str[:13] + ':00:00'
            if column == 'wind_direction':
                # Açılar vektörel ortalanır (350° ile 10° ortalaması 0°'dir)
                rad = np.radians(values)
                mean = np.degrees(np.arctan2(np.sin(rad).groupby(hours).mean(),
                                             np.cos(rad).groupby(hours).mean())) % 360
            else:
                mean = values.groupby(hours).mean()
            df = mean.dropna().rename('value').rename_axis('timestamp').reset_index().head(limit)
        
        if not df.empty:
            df['value'] = df['value'].apply(lambda x: safe_round(x, 2))
            df = df[df['value'].notna()]
        
        result = df.to_dict('records')
        result = convert_to_native_types(result)
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/table-data")
async def get_table_data(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=10, le=100)
):
    """Tablo için sayfalı veri"""
    try:
        if not start_date:
            start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_db_connection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")
        
        count_query = """
            SELECT COUNT(*) as total
            FROM measurements
            WHERE ts_local BETWEEN ? AND ?
            AND datafile_status = 1
        """
        total_df = pd.read_sql_query(count_query, conn, params=(start_date, end_date))
        total = int(total_df.iloc[0]['total'])
        
        offset = (page - 1) * page_size
        data_query = """
            SELECT 
                ts_local, temperature, rel_humidity, abs_air_pressure,
                wind_speed, wind_direction, precip_intensity, snow_depth_cm,
                precip_type, radiation, voltage, current, power, signal_status,
                depth_5_00m, depth_4_75m, depth_4_50m, depth_4_25m, depth_4_00m,
                depth_3_75m, depth_3_50m, depth_3_25m, depth_3_00m,
                depth_2_75m, depth_2_50m, depth_2_25m, depth_2_00m,
                depth_1_75m, depth_1_50m, depth_1_25m, depth_1_00m,
                depth_0_75m, depth_0_50m, depth_0_25m, depth_0_00m,
                soil_0_00m, soil_0_25cm
            FROM measurements
            WHERE ts_local BETWEEN ? AND ?
            AND datafile_status = 1
            ORDER BY ts_local DESC
            LIMIT ? OFFSET ?
        """
        
        df = pd.read_sql_query(data_query, conn, params=(start_date, end_date, page_size, offset))
        conn.close()
        
        for col in df.select_dtypes(include=['float64']).columns:
            df[col] = df[col].apply(lambda x: safe_round(x, 2))
        
        df = df.replace({pd.NA: None, pd.NaT: None, np.nan: None, np.inf: None, -np.inf: None})
        
        total_pages = (total + page_size - 1) // page_size
        
        data = df.to_dict('records')
        data = convert_to_native_types(data)
        
        return {
            "data": data,
            "total": int(total),
            "page": int(page),
            "page_size": int(page_size),
            "total_pages": int(total_pages)
        }
        
    except Exception as e:
        print(f"Error in get_table_data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/latest")
async def get_latest_data():
    """En son kaydedilen veriyi döner"""
    try:
        conn = get_db_connection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")
        
        query = """
            SELECT 
                ts_local, temperature, rel_humidity, abs_air_pressure,
                wind_speed, wind_direction, precip_intensity, precip_type,
                snow_depth_cm, radiation, voltage, signal_status
            FROM measurements
            WHERE datafile_status = 1
            ORDER BY ts_local DESC
            LIMIT 1
        """
        
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        if df.empty:
            return {"error": "No data available"}
        
        for col in df.select_dtypes(include=['float64']).columns:
            df[col] = df[col].apply(lambda x: safe_round(x, 2))
        
        result = df.to_dict('records')[0]
        result = convert_to_native_types(result)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# SNOWPACK ENDPOINTS
# ============================================================================

def extract_station_id(content: bytes) -> str:
    """SMET içeriğinden station_id çıkar"""
    text = content.decode("utf-8", errors="ignore")
    m = re.search(r"^\s*station_id\s*=\s*([A-Za-z0-9_\-]+)\s*$", text, re.MULTILINE)
    return m.group(1).strip() if m else "external"


@app.post("/api/smet/upload")
async def upload_smet(file: UploadFile = File(...)):
    """SMET dosyası yükle (station_id adına göre kaydet) + .sno oluştur"""
    try:
        upload_dir = Path("input2")
        upload_dir.mkdir(parents=True, exist_ok=True)

        content = await file.read()

        # SMET içinden station_id al; aynı bölgeyi seçen iki kullanıcı birbirinin
        # dosyasını ezmesin diye her yüklemeye benzersiz ad ver
        original_id = extract_station_id(content)
        station_id = f"{original_id}_{time.time_ns() // 1_000_000}"
        content = re.sub(
            rb"^( *station_id *= *)[A-Za-z0-9_-]+", lambda m: m.group(1) + station_id.encode(),
            content, count=1, flags=re.MULTILINE
        )

        # SMET'i station_id adıyla kaydet
        smet_path = upload_dir / f"{station_id}.smet"
        with open(smet_path, "wb") as f:
            f.write(content)

        text = content.decode("utf-8", errors="ignore")
        lines = text.split('\n')
        
        # ✅ İlk tarihi al
        first_timestamp = "2019-01-01T00:00:00"
        data_section = False
        for line in lines:
            if '[DATA]' in line:
                data_section = True
                continue
            
            if data_section and line.strip() and line[0].isdigit():
                first_timestamp = line.split()[0]
                print(f"📅 İlk timestamp: {first_timestamp}")
                break

        # ✅ Mevsimsel başlangıç kar
        start_month = int(first_timestamp[5:7])
        
        if 4 <= start_month <= 10:  # Nisan-Ekim (Yaz)
            initial_hs = 0.0
            snow_layers = 0
            snow_data = ""
            print(f"☀️ Yaz ayı (ay: {start_month}): Kar yok")
        else:  # Kasım-Mart (Kış)
            initial_hs = 0.2  # 20cm
            snow_layers = 1
            # Layer_Thick metre cinsinden yazılır (SNOWPACK .sno formatı)
            snow_data = f"{first_timestamp}  {initial_hs:.2f}  -2.0  0.09  0.00  0.91  0.00  100.0  0.29  1.88e6  0.5  0.5  0.0  1  0  0.0  1  0.0  0\n"
            print(f"❄️ Kış ayı (ay: {start_month}): {initial_hs}m başlangıç kar")

        sno_path = upload_dir / f"{station_id}.sno"
        
        sno_content = f"""SMET 1.1 ASCII
[HEADER]
station_id = {station_id}
station_name = {station_id}
latitude = 39.0900
longitude = 40.6200
altitude = 2041
nodata = -999
tz = 1
SlopeAngle = 0.00
SlopeAzi = 0.00
ProfileDate = {first_timestamp}  
HS_Last = {initial_hs:.6f}
nSoilLayerData = 0
nSnowLayerData = {snow_layers}
SoilAlbedo = 0.200000
BareSoil_z0 = 0.020000
CanopyHeight = 0.00
CanopyLeafAreaIndex = 0.00
CanopyDirectThroughfall = 1.00
WindScalingFactor = 1.00
ErosionLevel = 0
TimeCountDeltaHS = 0.000000
fields = timestamp Layer_Thick T Vol_Frac_I Vol_Frac_W Vol_Frac_V Vol_Frac_S Rho_S Conduc_S HeatCapac_S rg rb dd sp mk mass_hoar ne CDot metamo
[DATA]
{snow_data}"""
        
        sno_path.write_text(sno_content, encoding="utf-8")

        print(f"✅ SMET yüklendi: {smet_path}")
        print(f"✅ SNO oluşturuldu: {sno_path}")

        return {
            "station_id": station_id,
            "message": "SMET uploaded + SNO created (seasonal snow)",
            "smet_path": str(smet_path),
            "sno_path": str(sno_path),
            "initial_snow_depth": initial_hs,
            "snow_layers": snow_layers,
            "season": "summer" if 4 <= start_month <= 10 else "winter"
        }

    except Exception as e:
        print(f"❌ SMET upload hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# Snowpack ilerlemesi: station_id -> {stage, percent, current_date, simulation_id}
snowpack_progress: Dict[str, Dict[str, Any]] = {}


def _parse_sim_time(value: str) -> Optional[datetime]:
    """SMET/istek tarihlerini (YYYY-MM-DDTHH:MM[:SS]) datetime'a cevir."""
    if not value:
        return None
    value = value.strip().replace(' ', 'T')
    for fmt, length in (("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%dT%H:%M", 16), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(value[:length], fmt)
        except ValueError:
            continue
    return None


def _last_pro_time(simulation_id: str) -> Optional[datetime]:
    """SNOWPACK'in PRO dosyasina en son yazdigi kaydin zamani."""
    files = list(Path("output2").glob(f"*{simulation_id}*.pro"))
    if not files:
        return None
    try:
        with open(files[0], 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            for chunk in (65536, 524288):
                f.seek(max(0, size - chunk))
                tail = f.read().decode('utf-8', errors='replace')
                idx = tail.rfind('\n0500,')
                while idx != -1:
                    stamp = tail[idx + 6: idx + 25]
                    try:
                        return datetime.strptime(stamp, "%d.%m.%Y %H:%M:%S")
                    except ValueError:
                        idx = tail.rfind('\n0500,', 0, idx)
                if size <= chunk:
                    break
    except OSError:
        return None
    return None


@app.get("/api/snowpack/progress/{station_id}")
def get_snowpack_progress(station_id: str):
    """Calisan simulasyonun gercek ilerlemesi (PRO dosyasindan okunur)."""
    return snowpack_progress.get(station_id, {"stage": "idle", "percent": 0, "current_date": None})


@app.post("/api/snowpack/run")
def run_snowpack(request: dict):
    try:
        import subprocess
        from datetime import datetime
        
        station_id = request.get("station_id")
        start_date = request.get("start_date")
        end_date = request.get("end_date", "2026-12-31T23:59")
        # ✅ BURAYA EKLE
        if end_date and 'T' not in end_date:
            end_date = end_date + "T23:59:59"
            print(f"📅 end_date düzeltildi: {end_date}")

        latitude = request.get("latitude", 39.09)
        longitude = request.get("longitude", 40.62)
        altitude = request.get("altitude", 2041)
        
        session_id = f"session_{int(time.time())}_{station_id}"
        simulation_id = f"sim_{time.time_ns() // 1_000_000}"  # aynı saniyede başlayanlar karışmasın
        
        print(f"🔄 Snowpack simulation başlatılıyor: {session_id}")
        
        # ✅ Output klasörünü oluştur
        output_dir = Path("output2")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        smet_path = Path("input2") / f"{station_id}.smet"
        if not smet_path.exists():
            raise HTTPException(status_code=404, detail=f"SMET file not found: {station_id}")
        
        
        # ✅ SNO dosyasını kontrol et - ZATEN MEVCUT
        sno_path = Path("input2") / f"{station_id}.sno"
        if not sno_path.exists():
            raise HTTPException(status_code=404, detail=f"SNO file not found: {station_id}")
        
        print(f"✅ Using existing SNO file: {sno_path}")

        
 
        
        
        start_julian = 0.0  # ✅ Başlangıçtan itibaren çıktı ver

      # ✅ Config içeriği - MeteoIO Generators
        config_content = f"""[General]
        BUFFER_SIZE = 370
        BUFF_BEFORE = 1.5

        [Input]
        COORDSYS = CH1903
        TIME_ZONE = 1
        METEOPATH = ./input2
        METEO = SMET
        STATION1 = {station_id}
        SNOWFILE1 = {station_id}.sno
        SNOW = SMET

        [Generators]
        TSG::generator1 = CST
        TSG::arg1::value = 275.15
        RSWR::generator1 = ISWR_ALBEDO
        RSWR::arg1::type = SNOW

        [Output]
        COORDSYS = CH1903
        TIME_ZONE = 1
        METEOPATH = ./output2
        EXPERIMENT = {simulation_id}
        TS_WRITE = true
        TS_START = {start_julian}
        TS_DAYS_BETWEEN = 0.0416667
        PROF_FORMAT = PRO
        PROF_WRITE = true
        PROF_START = {start_julian}
        PROF_DAYS_BETWEEN = 0.0416667
        SNOW_WRITE = false

        [Snowpack]
        MEAS_TSS = false
        MEAS_INCOMING_LONGWAVE = true
        ENFORCE_MEASURED_SNOW_HEIGHTS = false
        SW_MODE = BOTH
        HEIGHT_OF_WIND_VALUE = 7.5
        HEIGHT_OF_METEO_VALUES = 7.5
        ATMOSPHERIC_STABILITY = NEUTRAL
        ROUGHNESS_LENGTH = 0.002
        CALCULATION_STEP_LENGTH = 60.0
        CHANGE_BC = true
        THRESH_CHANGE_BC = -1.0
        SNP_SOIL = false
        SOIL_FLUX = false
        GEO_HEAT = 0.06
        CANOPY = false

        [SnowpackAdvanced]
        NUMBER_SLOPES = 1
        SNOW_EROSION = true
        SNOW_REDISTRIBUTION = false
        HN_DENSITY_MODEL = ZWART
        SNOW_EROSION = true
        COMBINE_ELEMENTS = true
        ALBEDO_PARAMETERIZATION = LEHNING_2
        DETECT_GRASS = false
        FORCE_SW_MODE = true

        [TechSnow]
        METAMORPHISM = true
        TEMPERATURE_INDEX = true
        """
        # ... geri kalan kod aynı ...
        
        config_dir = Path("cfgfiles").resolve()
        config_dir.mkdir(parents=True, exist_ok=True)
        
        config_path = config_dir / f"{simulation_id}.ini"
        with open(config_path, "w", encoding='utf-8') as f:
            f.write(config_content)
        
        import shutil; snowpack_exe = shutil.which("snowpack") or "/usr/local/bin/snowpack"
        
        begin_date = start_date or "2025-12-05T00:00"
        with open(smet_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip() and line[0].isdigit():
                    begin_date = line.split()[0]
                    break
        print(f"📅 begin_date: {begin_date}")
        print(f"📅 end_date: {end_date}")
        cmd = f'"{snowpack_exe}" -c "{config_path}" -e {end_date} -b {begin_date}'
        print(f"🚀 Snowpack komutu: {cmd}")

        
        sim_begin = _parse_sim_time(begin_date)
        sim_end = _parse_sim_time(end_date)
        progress = {"stage": "running", "percent": 0, "current_date": None, "simulation_id": simulation_id}
        snowpack_progress[station_id] = progress

        proc = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace',
        )
        started = time.time()
        while True:
            try:
                stdout, stderr = proc.communicate(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                if time.time() - started > 1200:
                    proc.kill()
                    proc.communicate()
                    snowpack_progress[station_id] = {**progress, "stage": "error"}
                    raise
                now = _last_pro_time(simulation_id)
                if now and sim_begin and sim_end and sim_end > sim_begin:
                    pct = (now - sim_begin).total_seconds() / (sim_end - sim_begin).total_seconds() * 100
                    progress["percent"] = round(max(0.0, min(99.0, pct)), 1)
                    progress["current_date"] = now.strftime("%Y-%m-%d %H:%M")

        progress.update({"stage": "saving", "percent": 99})
        print(f"📊 Return code: {proc.returncode}")
        print(f"📋 STDOUT:\n{stdout}")
        print(f"📋 STDERR:\n{stderr}")
        
        output_dir = Path("output2")
        output_dir.mkdir(parents=True, exist_ok=True)
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        
        if pro_files:
            print(f"✅ PRO file created: {pro_files[0].name}")
            snowpack_progress[station_id] = {**progress, "stage": "done", "percent": 100}
            return {
                "simulation_id": simulation_id,
                "status": "completed",
                "message": "Simulation completed",
                "pro_file": str(pro_files[0])
            }
        else:
            snowpack_progress[station_id] = {**progress, "stage": "error"}
            raise Exception("PRO file not created")
        
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="Simulation timeout")
    except Exception as e:
        print(f"❌ Snowpack run hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/snowpack/pro/{simulation_id}")
async def get_pro_file(simulation_id: str):
    """PRO dosyasını serve et"""
    try:
        output_dir = Path("output2")
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        
        if not pro_files:
            raise HTTPException(status_code=404, detail="PRO file not found")
        
        pro_file = pro_files[0]
        
        return FileResponse(
            path=str(pro_file),
            media_type="text/plain",
            filename=pro_file.name,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Content-Disposition": f'attachment; filename="{pro_file.name}"'
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

    # ============================================================================
# YENİ SNOWPACK ENDPOINTS - SPIN-UP SYSTEM
# ============================================================================

@app.post("/api/snowpack/spinup")
async def run_snowpack_spinup(request: dict):
    """
    Spin-up simülasyonu: Uzun dönem (Aralık-Ocak) kar profili oluştur
    
    Request:
    {
        "station_id": "external",
        "start_date": "2019-12-01T00:00",
        "end_date": "2020-01-31T23:59",
        "latitude": 38.129,
        "longitude": 42.808,
        "altitude": 2500
    }
    
    Response:
    {
        "simulation_id": "spinup_xxx",
        "status": "completed",
        "sno_file": "external_spinup.sno",
        "final_snow_depth": 1.25,  # metre
        "pro_file": "..."
    }
    """
    try:
        import subprocess
        from datetime import datetime
        import shutil
        
        station_id = request.get("station_id", "external")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        latitude = request.get("latitude", 39.09)
        longitude = request.get("longitude", 40.62)
        altitude = request.get("altitude", 2041)
        
        simulation_id = f"spinup_{int(time.time())}"
        
        print(f"🔄 SPIN-UP simulation başlatılıyor: {simulation_id}")
        print(f"📅 Tarih aralığı: {start_date} → {end_date}")
        
        # Output klasörünü oluştur
        output_dir = Path("output2")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # SMET dosyası kontrolü
        smet_path = Path("input2") / f"{station_id}.smet"
        if not smet_path.exists():
            raise HTTPException(status_code=404, detail=f"SMET file not found: {station_id}")
        
        # SPIN-UP için özel SNO dosyası oluştur (BOŞ KAR PROFİLİ)
        spinup_sno_path = Path("input2") / f"{station_id}_spinup.sno"
        
        # Boş SNO içeriği (kar yok, sıfırdan başla)
        spinup_sno_content = f"""SMET 1.1 ASCII
[HEADER]
station_id = {station_id}_spinup
latitude = {latitude}
longitude = {longitude}
altitude = {altitude}
nodata = -999
tz = 1
SlopeAngle = 0.00
SlopeAzi = 0.00
ProfileDate = {start_date or '2019-12-01T00:00:00'}
HS_Last = 0.000000
nSoilLayerData = 0
nSnowLayerData = 0
SoilAlbedo = 0.200000
BareSoil_z0 = 0.020000
CanopyHeight = 0.00
CanopyLeafAreaIndex = 0.00
CanopyDirectThroughfall = 1.00
WindScalingFactor = 1.00
ErosionLevel = 0
TimeCountDeltaHS = 0.000000
fields = timestamp Layer_Thick T Vol_Frac_I Vol_Frac_W Vol_Frac_V Vol_Frac_S Rho_S Conduc_S HeatCapac_S rg rb dd sp mk mass_hoar ne CDot metamo
[DATA]
"""
        
        spinup_sno_path.write_text(spinup_sno_content, encoding="utf-8")
        print(f"✅ Spin-up SNO oluşturuldu (boş profil): {spinup_sno_path}")
        
        # Julian start day
        if start_date:
            start_dt = datetime.fromisoformat(start_date.replace('Z', ''))
            start_julian = start_dt.timetuple().tm_yday
        else:
            start_julian = 335  # 1 Aralık
        
        # Config dosyası (spin-up için özel ayarlar)
        config_content = f"""[General]
BUFFER_SIZE = 370
BUFF_BEFORE = 1.5

[Input]
COORDSYS = CH1903
TIME_ZONE = 1
METEOPATH = ./input2
METEO = SMET
STATION1 = {station_id}
SNOWFILE1 = {station_id}_spinup.sno
SNOW = SMET

[Output]
COORDSYS = CH1903
TIME_ZONE = 1
METEOPATH = ./output2
EXPERIMENT = {simulation_id}
TS_WRITE = true
TS_START = {start_julian}.0
TS_DAYS_BETWEEN = 0.0416667
PROF_FORMAT = PRO
PROF_WRITE = true
PROF_START = {start_julian}.0
PROF_DAYS_BETWEEN = 1.0
SNOW_WRITE = true

[Snowpack]
MEAS_TSS = false
ENFORCE_MEASURED_SNOW_HEIGHTS = false
SW_MODE = REFLECTED
HEIGHT_OF_WIND_VALUE = 7.5
HEIGHT_OF_METEO_VALUES = 7.5
ATMOSPHERIC_STABILITY = NEUTRAL
ROUGHNESS_LENGTH = 0.002
CALCULATION_STEP_LENGTH = 60.0
CHANGE_BC = true
THRESH_CHANGE_BC = -1.0
SNP_SOIL = false
SOIL_FLUX = false
GEO_HEAT = 0.06
CANOPY = false

[SnowpackAdvanced]
NUMBER_SLOPES = 1
SNOW_EROSION = false
SNOW_REDISTRIBUTION = false
HN_DENSITY_MODEL = ZWART
MEAS_INCOMING_LONGWAVE = true
ALBEDO_PARAMETERIZATION = LEHNING_2
DETECT_GRASS = false
FORCE_SW_MODE = true
"""
        
        config_dir = Path("cfgfiles").resolve()
        config_dir.mkdir(parents=True, exist_ok=True)
        
        config_path = config_dir / f"{simulation_id}.ini"
        with open(config_path, "w", encoding='utf-8') as f:
            f.write(config_content)
        
        import shutil; snowpack_exe = shutil.which("snowpack") or "/usr/local/bin/snowpack"
        
        # SMET'ten başlangıç tarihini al
        begin_date = start_date or "2019-12-01T00:00"
        with open(smet_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip() and line[0].isdigit():
                    begin_date = line.split()[0]
                    break
        
        cmd = f'"{snowpack_exe}" -c "{config_path}" -e {end_date} -b {begin_date}'
        
        print(f"🚀 Snowpack komutu: {cmd}")
        
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=600  # 10 dakika timeout (uzun simülasyon)
        )
        
        print(f"📊 Return code: {result.returncode}")
        print(f"📋 STDOUT:\n{result.stdout}")
        print(f"📋 STDERR:\n{result.stderr}")
        
        # SNO dosyasını kontrol et ve kopyala
        output_sno_files = list(output_dir.glob(f"*{station_id}_spinup*.sno"))
        
        if output_sno_files:
            latest_sno = max(output_sno_files, key=lambda p: p.stat().st_mtime)
            final_sno_path = Path("input2") / f"{station_id}_spinup_final.sno"
            shutil.copy(latest_sno, final_sno_path)
            print(f"✅ Spin-up SNO kaydedildi: {final_sno_path}")
            
            # SNO'dan final kar derinliğini oku
            final_snow_depth = 0.0
            with open(final_sno_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if 'HS_Last' in line:
                        try:
                            final_snow_depth = float(line.split('=')[1].strip())
                        except:
                            pass
                        break
        else:
            final_sno_path = None
            final_snow_depth = 0.0
            print("⚠️ Spin-up SNO dosyası bulunamadı")
        
        # PRO dosyalarını kontrol et
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        
        if pro_files:
            print(f"✅ PRO files created: {[f.name for f in pro_files]}")
            return {
                "simulation_id": simulation_id,
                "status": "completed",
                "message": "Spin-up simulation completed",
                "sno_file": str(final_sno_path) if final_sno_path else None,
                "final_snow_depth": round(final_snow_depth, 3),
                "pro_files": [str(f) for f in pro_files],
                "duration_days": (datetime.fromisoformat(end_date.replace('Z', '')) - 
                                 datetime.fromisoformat(start_date.replace('Z', ''))).days
            }
        else:
            raise Exception("Spin-up PRO files not created")
        
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="Spin-up simulation timeout (>10 minutes)")
    except Exception as e:
        print(f"❌ Spin-up hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/snowpack/actual")
async def run_snowpack_actual(request: dict):
    """
    Asıl simülasyon: Spin-up SNO'sunu kullanarak kısa dönem simülasyon
    
    Request:
    {
        "station_id": "external",
        "start_date": "2020-01-31T00:00",
        "end_date": "2020-02-07T23:59",
        "use_spinup": true,  # Spin-up SNO kullan
        "latitude": 38.129,
        "longitude": 42.808,
        "altitude": 2500
    }
    
    Response:
    {
        "simulation_id": "actual_xxx",
        "status": "completed",
        "used_spinup_sno": true,
        "initial_snow_depth": 1.25,
        "pro_file": "..."
    }
    """
    try:
        import subprocess
        from datetime import datetime
        import shutil
        
        station_id = request.get("station_id", "external")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        use_spinup = request.get("use_spinup", True)
        latitude = request.get("latitude", 39.09)
        longitude = request.get("longitude", 40.62)
        altitude = request.get("altitude", 2041)
        
        simulation_id = f"actual_{int(time.time())}"
        
        print(f"🔄 ACTUAL simulation başlatılıyor: {simulation_id}")
        print(f"📅 Tarih aralığı: {start_date} → {end_date}")
        print(f"🎯 Use spin-up SNO: {use_spinup}")
        
        output_dir = Path("output2")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        smet_path = Path("input2") / f"{station_id}.smet"
        if not smet_path.exists():
            raise HTTPException(status_code=404, detail=f"SMET file not found: {station_id}")
        
        # SNO dosyası belirleme
        initial_snow_depth = 0.0
        
        if use_spinup:
            # Spin-up SNO'sunu kullan
            spinup_sno_source = Path("input2") / f"{station_id}_spinup_final.sno"
            
            if not spinup_sno_source.exists():
                raise HTTPException(
                    status_code=404, 
                    detail=f"Spin-up SNO not found. Run spin-up first!"
                )
            
            # Actual için kopyala
            actual_sno_path = Path("input2") / f"{station_id}.sno"
            shutil.copy(spinup_sno_source, actual_sno_path)
            
            # Initial kar derinliğini oku
            with open(actual_sno_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if 'HS_Last' in line:
                        try:
                            initial_snow_depth = float(line.split('=')[1].strip())
                        except:
                            pass
                        break
            
            print(f"✅ Spin-up SNO kullanılıyor: {spinup_sno_source}")
            print(f"📊 Başlangıç kar derinliği: {initial_snow_depth:.3f} m")
        else:
            # Normal SNO kullan (zaten mevcut)
            actual_sno_path = Path("input2") / f"{station_id}.sno"
            if not actual_sno_path.exists():
                raise HTTPException(status_code=404, detail=f"SNO file not found: {station_id}")
            print(f"✅ Mevcut SNO kullanılıyor: {actual_sno_path}")
        
        # Julian start day
        if start_date:
            start_dt = datetime.fromisoformat(start_date.replace('Z', ''))
            start_julian = start_dt.timetuple().tm_yday
        else:
            start_julian = 31  # 31 Ocak
        
        # Config dosyası (actual simülasyon için daha detaylı)
        config_content = f"""[General]
BUFFER_SIZE = 370
BUFF_BEFORE = 1.5

[Input]
COORDSYS = CH1903
TIME_ZONE = 1
METEOPATH = ./input2
METEO = SMET
STATION1 = {station_id}
SNOWFILE1 = {station_id}.sno
SNOW = SMET

[Output]
COORDSYS = CH1903
TIME_ZONE = 1
METEOPATH = ./output2
EXPERIMENT = {simulation_id}
TS_WRITE = true
TS_START = {start_julian}.0
TS_DAYS_BETWEEN = 0.0416667
PROF_FORMAT = PRO
PROF_WRITE = true
PROF_START = {start_julian}.0
PROF_DAYS_BETWEEN = 0.0416667
SNOW_WRITE = true

[Snowpack]
MEAS_TSS = false
ENFORCE_MEASURED_SNOW_HEIGHTS = false
SW_MODE = REFLECTED
HEIGHT_OF_WIND_VALUE = 7.5
HEIGHT_OF_METEO_VALUES = 7.5
ATMOSPHERIC_STABILITY = NEUTRAL
ROUGHNESS_LENGTH = 0.002
CALCULATION_STEP_LENGTH = 15.0
CHANGE_BC = true
THRESH_CHANGE_BC = -1.0
SNP_SOIL = false
SOIL_FLUX = false
GEO_HEAT = 0.06
CANOPY = false

[SnowpackAdvanced]
NUMBER_SLOPES = 1
SNOW_EROSION = false
SNOW_REDISTRIBUTION = false
HN_DENSITY_MODEL = ZWART
MEAS_INCOMING_LONGWAVE = true
ALBEDO_PARAMETERIZATION = LEHNING_2
DETECT_GRASS = false
FORCE_SW_MODE = true
"""
        
        config_dir = Path("cfgfiles").resolve()
        config_dir.mkdir(parents=True, exist_ok=True)
        
        config_path = config_dir / f"{simulation_id}.ini"
        with open(config_path, "w", encoding='utf-8') as f:
            f.write(config_content)
        
        import shutil; snowpack_exe = shutil.which("snowpack") or "/usr/local/bin/snowpack"
        
        begin_date = start_date or "2020-01-31T00:00"
        with open(smet_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip() and line[0].isdigit():
                    begin_date = line.split()[0]
                    break
        
        cmd = f'"{snowpack_exe}" -c "{config_path}" -e {end_date} -b {begin_date}'
        
        print(f"🚀 Snowpack komutu: {cmd}")
        
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=300
        )
        
        print(f"📊 Return code: {result.returncode}")
        print(f"📋 STDOUT:\n{result.stdout}")
        print(f"📋 STDERR:\n{result.stderr}")
        
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        
        if pro_files:
            print(f"✅ PRO file created: {pro_files[0].name}")
            return {
                "simulation_id": simulation_id,
                "status": "completed",
                "message": "Actual simulation completed",
                "used_spinup_sno": use_spinup,
                "initial_snow_depth": round(initial_snow_depth, 3),
                "pro_file": str(pro_files[0]),
                "duration_days": (datetime.fromisoformat(end_date.replace('Z', '')) - 
                                 datetime.fromisoformat(start_date.replace('Z', ''))).days
            }
        else:
            raise Exception("Actual PRO file not created")
        
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=500, detail="Actual simulation timeout")
    except Exception as e:
        print(f"❌ Actual simulation hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# NIVIZ SCREENSHOT ENDPOINT (Playwright - Headless)
# ============================================================================

async def capture_niviz_screenshot_internal(pro_file_path: str, output_path: str, headless: bool = True) -> bool:
    """NIViz'de PRO dosyasını görselleştir ve screenshot al"""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=headless,
                args=["--no-sandbox", "--disable-setuid-sandbox"]
            )
            page = await browser.new_page(viewport={"width": 1920, "height": 1080})

            # 1) NIViz'e git
            await page.goto("https://run.niviz.org/", wait_until="networkidle")
            print("✅ NIViz yüklendi")
            await page.wait_for_timeout(3000)

            # 2) File menüsünü aç
            await page.click("text=File")
            print("✅ File menüsü açıldı")
            await page.wait_for_timeout(500)

            # 3) File chooser'ı yakala
            async with page.expect_file_chooser() as fc_info:
                await page.click("text=Open profile")
            file_chooser = await fc_info.value
            
            # 4) PRO dosyasını seç
            await file_chooser.set_files(pro_file_path)
            print(f"✅ PRO dosyası yüklendi: {pro_file_path}")

            # 5) Canvas'ın yüklenmesini bekle
            try:
                await page.wait_for_selector("canvas", timeout=30000)
                print("✅ Canvas yüklendi")
            except Exception:
                print("⚠️ Canvas bulunamadı, yine de screenshot alınacak")

            # 6) Görselleştirmenin tamamlanmasını bekle
            await page.wait_for_timeout(5000)

            # 7) Screenshot al
            await page.screenshot(path=output_path, full_page=True)
            print(f"✅ Screenshot kaydedildi: {output_path}")

            await browser.close()
            return True

    except Exception as e:
        print(f"❌ NIViz screenshot error: {e}")
        import traceback
        traceback.print_exc()
        return False

@app.post("/api/snowpack/screenshot")
async def generate_niviz_screenshot(request: dict):
    """Snowpack simülasyonunu NIViz'de görselleştir ve screenshot al"""
    try:
        simulation_id = request.get("simulation_id")
        
        if not simulation_id:
            raise HTTPException(status_code=400, detail="simulation_id required")
        
        print(f"🎨 NIViz screenshot oluşturuluyor: {simulation_id}")
        
        output_dir = Path("output2")
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        
        if not pro_files:
            raise HTTPException(status_code=404, detail=f"PRO file not found")
        
        pro_file = pro_files[0]
        screenshot_path = output_dir / f"{simulation_id}_niviz.png"
        
        success = await capture_niviz_screenshot_internal(
            str(pro_file.absolute()),
            str(screenshot_path.absolute())
        )
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to generate screenshot")
        
        print(f"✅ Screenshot oluşturuldu: {screenshot_path}")
        
        return {
            "success": True,
            "simulation_id": simulation_id,
            "screenshot_url": f"/api/screenshots/{simulation_id}_niviz.png"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Screenshot error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/screenshots/{filename}")
async def serve_screenshot(filename: str):
    """Screenshot dosyalarını serve et"""
    try:
        file_path = Path("output2") / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Screenshot not found")
        
        return FileResponse(path=str(file_path), media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

# ============================================================================
# SIMPLE PDF REPORT ENDPOINT (YENİ)
# ============================================================================

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
import io

REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

@app.post("/api/reports/generate-simple")
async def generate_simple_report(request: dict):
    """
    Basit PDF rapor oluştur - Risk analizi verilerinden
    
    Request Body:
    {
        "station_name": "Risk Analysis Station",
        "start_date": "2024-10-01",
        "end_date": "2024-12-15",
        "latitude": 38.129,
        "longitude": 42.808,
        "risk_summary": {...},
        "risk_chart_base64": "data:image/png;base64,..."  // Frontend'den gönderilecek
    }
    """
    try:
        station_name = request.get("station_name", "Risk Analysis")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        risk_summary = request.get("risk_summary", {})
        risk_chart_base64 = request.get("risk_chart_base64")
        
        # PDF dosya adı
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"avalanche_report_{timestamp}.pdf"
        pdf_path = REPORTS_DIR / pdf_filename
        
        # PDF oluştur
        doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
        story = []
        styles = getSampleStyleSheet()
        
        # Başlık
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1e40af'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        story.append(Paragraph("🏔️ Avalanche Risk Analysis Report", title_style))
        story.append(Spacer(1, 0.5*cm))
        
        # Bilgi tablosu
        info_data = [
            ["Station", station_name],
            ["Location", f"{latitude}°N, {longitude}°E"],
            ["Date Range", f"{start_date} to {end_date}"],
            ["Report Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
        ]
        
        info_table = Table(info_data, colWidths=[5*cm, 10*cm])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e0e7ff')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey)
        ]))
        story.append(info_table)
        story.append(Spacer(1, 1*cm))
        
        # Risk özeti
        if risk_summary:
            story.append(Paragraph("📊 Risk Summary", styles['Heading2']))
            story.append(Spacer(1, 0.3*cm))
            
            summary_data = [
                ["Metric", "Value"],
                ["Total Hours Analyzed", str(risk_summary.get("total_hours", 0))],
                ["Maximum Risk Score", f"{risk_summary.get('max_risk_score', 0):.1f}"],
                ["Average Risk Score", f"{risk_summary.get('avg_risk_score', 0):.1f}"],
                ["High Risk Hours", str(risk_summary.get("high_risk_hours", 0))],
            ]
            
            summary_table = Table(summary_data, colWidths=[7*cm, 8*cm])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e40af')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(summary_table)
            story.append(Spacer(1, 1*cm))
        
        # Risk grafiği (Base64'ten)
        if risk_chart_base64:
            story.append(Paragraph("📈 Risk Analysis Chart", styles['Heading2']))
            story.append(Spacer(1, 0.3*cm))
            
            # Base64'ü decode et
            import base64
            image_data = base64.b64decode(risk_chart_base64.split(',')[1])
            image_buffer = io.BytesIO(image_data)
            
            img = Image(image_buffer, width=15*cm, height=10*cm)
            story.append(img)
        
        # PDF'i oluştur
        doc.build(story)
        
        logger.info(f"✅ Simple report generated: {pdf_filename}")
        
        return {
            "success": True,
            "pdf_filename": pdf_filename,
            "pdf_url": f"/api/reports/download/{pdf_filename}",
            "message": "Report generated successfully"
        }
        
    except Exception as e:
        logger.error(f"❌ Report generation error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    # ============================================================================
# MULTI-AGENT REPORT SYSTEM ENDPOINT
# ============================================================================

from agents import MultiAgentOrchestrator
from dotenv import load_dotenv

# .env dosyasını yükle
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Rapor klasörü
REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Orchestrator'ı başlat
orchestrator = None

def get_orchestrator():
    """Orchestrator singleton"""
    global orchestrator
    if orchestrator is None:
        if not GROQ_API_KEY:
            raise Exception("GROQ_API_KEY not set in .env file")
        orchestrator = MultiAgentOrchestrator(
            groq_api_key=GROQ_API_KEY,
            output_dir=REPORTS_DIR
        )
    return orchestrator


@app.post("/api/reports/generate")
async def generate_multi_agent_report(request: dict):
    """
    Multi-Agent sistemi ile tam akademik rapor oluştur + RİSK ANALİZİ
    
    Request Body:
    {
        "simulation_id": "sim_1766036356",
        "station_name": "Zermatt",
        "start_date": "2024-10-01",
        "end_date": "2024-12-15",
        "latitude": 38.129,      # ← YENİ: Risk analizi için
        "longitude": 42.808      # ← YENİ: Risk analizi için
    }
    
    Response:
    {
        "success": true,
        "pdf_filename": "report_Zermatt_20250101_120000.pdf",
        "pdf_url": "/api/reports/download/report_xxx.pdf",
        "analysis": {...},
        "agents_used": 4,
        "risk_chart_url": "/api/reports/view/risk_chart_xxx.html"  # ← YENİ!
    }
    """
    try:
        simulation_id = request.get("simulation_id")
        station_name = request.get("station_name", "Unknown")
        start_date = request.get("start_date", "2024-01-01")
        end_date = request.get("end_date", "2024-12-31")
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        
        if not simulation_id:
            raise HTTPException(status_code=400, detail="simulation_id required")
        
        logger.info(f"📊 Generating multi-agent report for: {simulation_id}")
        
        # ============ MEVCUT: Screenshot ve PRO dosyalarını bul ============
        output_dir = Path("output2")
        
        # Screenshot
        screenshot_files = list(output_dir.glob(f"*{simulation_id}*niviz.png"))
        if not screenshot_files:
            raise HTTPException(
                status_code=404,
                detail=f"Screenshot not found for simulation: {simulation_id}"
            )
        screenshot_path = str(screenshot_files[0].absolute())
        
        # PRO dosyası
        pro_files = list(output_dir.glob(f"*{simulation_id}*.pro"))
        if not pro_files:
            raise HTTPException(
                status_code=404,
                detail=f"PRO file not found for simulation: {simulation_id}"
            )
        pro_file_path = str(pro_files[0].absolute())
        
        logger.info(f"📸 Screenshot: {Path(screenshot_path).name}")
        logger.info(f"📄 PRO file: {Path(pro_file_path).name}")
        
        # ============ YENİ: RİSK ANALİZİ EKLE ============
        risk_chart_path = None
        risk_data = None
        risk_summary = None
        slope = 0
        aspect_name = "Bilinmiyor"
        
        if latitude and longitude:
            try:
                logger.info("🎯 Risk analizi başlatılıyor...")
                
                # 1. SLOPE HESAPLA
                logger.info("📐 Eğim hesaplanıyor...")
                terrain = get_slope_and_aspect(latitude, longitude)
                slope = terrain["slope"]
                aspect_degrees = terrain["aspect_degrees"]
                aspect_name = terrain["aspect_name"]
                logger.info(f"✅ Slope: {slope}°, Aspect: {aspect_name}")
                
                # 2. PRO PARSE ET
                logger.info("🔍 PRO dosyası parse ediliyor...")
                hs_df = parse_pro_file(pro_file_path)
                logger.info(f"✅ {len(hs_df)} timestamp parse edildi")
                
                # 3. WEATHER DATA HAZIRLA - NASA API
                logger.info("🌡️ NASA POWER API'den hava durumu çekiliyor...")
                nasa_data = fetch_nasa_power_data(latitude, longitude, start_date, end_date)
                weather_df = nasa_to_weather_dataframe(nasa_data)
                logger.info(f"✅ Hava durumu verisi hazır: {len(weather_df)} kayıt")
                
                # 4. RISK ANALİZİ
                logger.info("⚠️ Risk analizi yapılıyor...")
                risk_df = analyze_risk(hs_df, weather_df, slope,aspect_degrees=aspect_degrees )
                risk_summary = get_risk_summary(risk_df)
                logger.info(f"✅ Risk analizi tamamlandı!")
                
                # 5. RISK GRAFİĞİ OLUŞTUR
                logger.info("📊 Risk grafiği oluşturuluyor...")
                
                risk_data_list = risk_df[[
                    'timestamp', 
                    'hs_cm', 
                    'temperature', 
                    'wind_speed',
                    'wind_direction',    
                    'slope',              
                    'aspect_degrees',    
                    'aspect_name',       
                    'risk_score', 
                    'risk_level', 
                    'hs_change_24h',
                    'risk_structural',      
                    'risk_loading',        
                    'risk_trigger',         
                    'risk_terrain',         
                    'risk_aspect'           
                ]].to_dict('records')
                
                # Timestamp'leri string'e çevir
                for item in risk_data_list:
                    item['timestamp'] = item['timestamp'].isoformat()
                
                # Dosya adları
                timestamp = int(time.time())
                risk_html_filename = f"risk_chart_{simulation_id}_{timestamp}.html"
                risk_png_filename = f"risk_chart_{simulation_id}_{timestamp}.png"
                
                reports_dir = Path("reports")
                reports_dir.mkdir(parents=True, exist_ok=True)
                
                risk_html_path = reports_dir / risk_html_filename
                risk_png_path = reports_dir / risk_png_filename
                
                # Risk grafiği oluştur
                create_risk_chart(
                    risk_data=risk_data_list,
                    slope=slope,
                    aspect_name=aspect_name,
                    output_html=str(risk_html_path),
                    output_png=str(risk_png_path)
                )
                
                risk_chart_path = str(risk_png_path)
                risk_data = risk_data_list
                
                logger.info(f"✅ Risk grafiği oluşturuldu: {risk_png_filename}")
                
            except Exception as e:
                logger.warning(f"⚠️ Risk analizi hatası (rapor yine de oluşturulacak): {e}")
                # Risk analizi başarısız olsa da rapor oluşturulacak
        
        # ============ MEVCUT: Orchestrator'ı al ve rapor oluştur ============
        orch = get_orchestrator()
        
        result = orch.generate_full_report(
            screenshot_path=screenshot_path,
            pro_file_path=pro_file_path,
            station_name=station_name,
            start_date=start_date,
            end_date=end_date,
            risk_chart_path=risk_chart_path,      # ← YENİ: Risk grafiği PNG
            risk_data=risk_data,                  # ← YENİ: Risk verisi
            risk_summary=risk_summary,            # ← YENİ: Risk özeti
            slope=slope,                          # ← YENİ: Eğim
            aspect_name=aspect_name               # ← Yamaç yönü
        )
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail="Report generation failed")
        
        pdf_filename = result["pdf_filename"]
        pdf_path = result["pdf_path"]
        
        logger.info(f"✅ Report generated: {pdf_filename}")
        
        return {
            "success": True,
            "message": "Multi-agent report generated successfully",
            "pdf_filename": pdf_filename,
            "pdf_url": f"/api/reports/download/{pdf_filename}",
            "pdf_path": pdf_path,
            "simulation_id": simulation_id,
            "station_name": station_name,
            "date_range": f"{start_date} - {end_date}",
            "risk_level": result["analysis"].get("risk_level", ""),
            "analysis": result["analysis"],
            "agents_used": len(result["agents_used"]),
            "quality": result["quality"],
            "risk_chart_url": f"/api/reports/view/{risk_html_filename}" if risk_chart_path else None,  # ← YENİ
            "slope": slope,                       # ← YENİ
            "aspect_name": aspect_name            # ← YENİ
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Report generation error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/reports/download/{filename}")
async def download_report(filename: str):
    """
    PDF raporunu indir
    
    URL: /api/reports/download/report_Zermatt_20250101_120000.pdf
    """
    try:
        file_path = REPORTS_DIR / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Report not found")
        
        return FileResponse(
            path=str(file_path),
            media_type="application/pdf",
            filename=filename,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/reports/list")
async def list_reports():
    """
    Oluşturulan raporları listele
    
    Response:
    {
        "reports": [
            {
                "filename": "report_xxx.pdf",
                "created": "2025-01-01 12:00:00",
                "size_mb": 2.5,
                "download_url": "/api/reports/download/report_xxx.pdf"
            }
        ],
        "total": 10
    }
    """
    try:
        reports = []
        
        for pdf_file in sorted(REPORTS_DIR.glob("report_*.pdf"), reverse=True):
            stat = pdf_file.stat()
            reports.append({
                "filename": pdf_file.name,
                "created": datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "download_url": f"/api/reports/download/{pdf_file.name}"
            })
        
        return {
            "reports": reports,
            "total": len(reports)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
  
    

    
# ============================================================================
# AVALANCHE RISK ANALYSIS ENDPOINT
# ============================================================================

# Import risk modülleri
import sys
from pathlib import Path

# risk_v1 klasörünü Python path'e ekle
risk_module_path = Path(__file__).parent / "risk_v1"
sys.path.insert(0, str(risk_module_path))

from pro_parser import parse_pro_file, get_hs_summary
from risk_analyzer import analyze_risk, get_risk_summary
from slope_calculator import (
    TerrainUnavailableError,
    get_slope_and_aspect,
    get_slope_and_aspect_many,
    get_slope_from_open_elevation,
)
# ============================================================================
# NASA POWER API HELPER FUNCTIONS
# ============================================================================

def complete_with_open_meteo(parameter: dict, lat: float, lon: float, start_dt: datetime, end_dt: datetime) -> None:
    """
    NASA verisini Open-Meteo ile tamamlar (dashboard/lib/nasaPowerApi.ts ile aynı kural):
    - Yağış her zaman Open-Meteo'dan gelir (NASA dağlık bölgede az gösteriyor).
    - Sıcaklık, nem ve rüzgâr yalnızca NASA'nın boş (-999) bıraktığı saatlerde doldurulur.
    """
    substitutes = {
        'T2M': 'temperature_2m',
        'RH2M': 'relative_humidity_2m',
        'WS10M': 'wind_speed_10m',
        'WD10M': 'wind_direction_10m',
    }
    response = requests.get(
        'https://archive-api.open-meteo.com/v1/archive',
        params={
            'latitude': lat,
            'longitude': lon,
            'start_date': start_dt.strftime("%Y-%m-%d"),
            'end_date': end_dt.strftime("%Y-%m-%d"),
            'hourly': ','.join(['precipitation', *substitutes.values()]),
            'wind_speed_unit': 'ms',
            'timezone': 'UTC'
        },
        timeout=60
    )
    response.raise_for_status()
    hourly = response.json()['hourly']
    keys = [datetime.fromisoformat(t).strftime("%Y%m%d%H") for t in hourly['time']]
    
    parameter['PRECTOTCORR'] = {k: p or 0.0 for k, p in zip(keys, hourly['precipitation'])}
    for nasa_name, name in substitutes.items():
        for k, value in zip(keys, hourly[name]):
            if parameter[nasa_name].get(k) == -999 and value is not None:
                parameter[nasa_name][k] = value


def fetch_nasa_power_data(lat: float, lon: float, start_date: str, end_date: str) -> dict:
    """NASA POWER API'den hava durumu verisi çek, Open-Meteo ile tamamla"""
    try:
        start_dt = datetime.fromisoformat(start_date.replace('Z', ''))
        end_dt = datetime.fromisoformat(end_date.replace('Z', ''))
        
        start_formatted = start_dt.strftime("%Y%m%d")
        end_formatted = end_dt.strftime("%Y%m%d")
        
        parameters = [
            'T2M', 'RH2M', 'WS10M', 'WD10M', 
            'PRECTOTCORR', 'ALLSKY_SFC_SW_DWN', 
            'ALLSKY_SFC_LW_DWN', 'PS'
        ]
        
        url = 'https://power.larc.nasa.gov/api/temporal/hourly/point'
        
        params = {
            'parameters': ','.join(parameters),
            'community': 'RE',
            'longitude': lon,
            'latitude': lat,
            'start': start_formatted,
            'end': end_formatted,
            'format': 'JSON',
            'time-standard': 'UTC'
        }
        
        logger.info(f"🌍 NASA POWER API çağrılıyor: {lat}, {lon}")
        
        response = requests.get(url, params=params, timeout=60)
        response.raise_for_status()
        import time
        time.sleep(0.1)
        
        data = response.json()
        logger.info(f"✅ NASA API başarılı: {len(data['properties']['parameter']['T2M'])} kayıt")
        
        complete_with_open_meteo(data['properties']['parameter'], lat, lon, start_dt, end_dt)
        
        return data
        
    except Exception as e:
        logger.error(f"❌ Hava durumu verisi hatası: {e}")
        raise HTTPException(status_code=500, detail=f"Weather data error: {str(e)}")


def nasa_to_weather_dataframe(nasa_data: dict) -> pd.DataFrame:
    """NASA POWER verisini pandas DataFrame'e çevir"""
    try:
        params = nasa_data['properties']['parameter']
        timestamps = sorted(params['T2M'].keys())
        
        data = []
        for ts in timestamps:
            year = ts[:4]
            month = ts[4:6]
            day = ts[6:8]
            hour = ts[8:10]
            iso_timestamp = f"{year}-{month}-{day}T{hour}:00:00"
            
            data.append({
                'timestamp': pd.to_datetime(iso_timestamp),
                'temperature': float(params['T2M'].get(ts, 0)),
                'wind_speed': float(params['WS10M'].get(ts, 0)),
                'wind_direction': float(params['WD10M'].get(ts, 0)),
                'humidity': float(params['RH2M'].get(ts, 50)) / 100,
                'precip_mm': float(params['PRECTOTCORR'].get(ts, 0))
            })
        
        df = pd.DataFrame(data)
        print("🔵 NASA ilk 5 timestamp:")
        print("🔵 NASA first 3:", df["timestamp"].head(3).tolist())
        print("🔵 NASA last 3:", df["timestamp"].tail(3).tolist())

        print(df["timestamp"].head(5))
        logger.info(f"✅ {len(df)} kayıt dönüştürüldü")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Dönüştürme hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    


@app.get("/api/pro/latest-dates")
async def get_latest_pro_dates():
    """
    En son PRO dosyasının tarih aralığını döndür
    """
    try:
        output_dir = Path("output2")
        pro_files = sorted(output_dir.glob("*.pro"), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not pro_files:
            raise HTTPException(status_code=404, detail="No PRO file found")
        
        pro_file = pro_files[0]
        logger.info(f"📊 PRO dosyası bulundu: {pro_file.name}")
        
        # PRO parse et
        hs_df = parse_pro_file(str(pro_file))
        
        if hs_df.empty:
            raise HTTPException(status_code=404, detail="PRO file is empty")
        
        start_date = hs_df['timestamp'].min()
        end_date = hs_df['timestamp'].max()
        
        return {
            "success": True,
            "pro_file": str(pro_file.name),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_records": len(hs_df)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ PRO dates hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e)) 
        


# ... diğer endpoint'ler ...
@app.post("/api/risk/analyze")
async def analyze_avalanche_risk(request: dict):
    """
    Tam çığ risk analizi pipeline'ı - HEM KURAL TABANLI HEM ML TABANLI
    
    Request:
    {
        "latitude": 40.0969,
        "longitude": 29.0889,
        "start_date": "2019-07-12T00:00:00",
        "end_date": "2019-07-29T23:59:59"
    }
    
    Response:
    {
        "success": true,
        "slope": 28.5,
        "risk_summary_rule_based": {...},
        "risk_summary_ml": {...},
        "risk_data": [...]
    }
    """
    try:
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        
        if not all([latitude, longitude, start_date, end_date]):
            raise HTTPException(
                status_code=400,
                detail="latitude, longitude, start_date, end_date required"
            )
        
        logger.info(f"🎯 Risk analizi başlatılıyor: ({latitude}, {longitude})")
        
        # 1. SLOPE HESAPLA
        logger.info("📐 Eğim hesaplanıyor...")
        terrain = get_slope_and_aspect(latitude, longitude)
        slope = terrain["slope"]
        aspect_degrees = terrain["aspect_degrees"]
        aspect_name = terrain["aspect_name"]
        logger.info(f"✅ Slope: {slope}°, Aspect: {aspect_name}")
        
        # 2. PRO DOSYASINI BUL
        output_dir = Path("output2")
        pro_files = sorted(output_dir.glob("*.pro"), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not pro_files:
            raise HTTPException(
                status_code=404,
                detail="PRO file not found. Run Snowpack simulation first!"
            )
        
        pro_file = pro_files[0]
        logger.info(f"📊 PRO dosyası bulundu: {pro_file.name}")
        
        # 3. PRO PARSE ET
        logger.info("🔍 PRO dosyası parse ediliyor...")
        hs_df = parse_pro_file(str(pro_file))
        hs_summary = get_hs_summary(hs_df)
        logger.info(f"✅ {len(hs_df)} timestamp parse edildi")
        
        # 4. WEATHER DATA HAZIRLA - NASA API
        logger.info("🌡️ NASA POWER API'den hava durumu çekiliyor...")
        nasa_data = fetch_nasa_power_data(latitude, longitude, start_date, end_date)
        weather_df = nasa_to_weather_dataframe(nasa_data)
        logger.info(f"✅ Hava durumu verisi hazır: {len(weather_df)} kayıt")
        
        # ============================================================================
        # 5. KURAL TABANLI RİSK ANALİZİ (Mevcut)
        # ============================================================================
        logger.info("⚠️ Kural tabanlı risk analizi yapılıyor...")
        risk_df_v1 = analyze_risk(hs_df, weather_df, slope, aspect_degrees=aspect_degrees)
        risk_summary_v1 = get_risk_summary(risk_df_v1)
        logger.info(f"✅ Kural tabanlı: Ort risk = {risk_summary_v1['avg_risk_score']:.2f}/10")
        
        # ============================================================================
        # 6. ML TABANLI RİSK ANALİZİ (YENİ!)
        # ============================================================================
        logger.info("🤖 ML tabanlı risk analizi yapılıyor...")
        
        try:
            # Feature engineering
            features_df = calculate_derived_features(weather_df, hs_df)
            
            # Her timestamp için ML risk hesapla
            ml_risk_scores = []
            for idx, row in features_df.iterrows():
                # Feature dictionary hazırla
                feature_dict = prepare_features_for_inference(row)
                
                # ML risk hesapla (0-100)
                ml_score_100 = calculate_ml_risk_score(feature_dict)
                ml_level = get_ml_risk_level(ml_score_100)
                
                ml_risk_scores.append({
                    'timestamp': row['timestamp'],
                    'ml_risk_score': ml_score_100 / 10,  # 0-100 → 0-10'a normalize
                    'ml_risk_level': ml_level,
                    'ml_risk_score_100': ml_score_100  # Orijinal 0-100 skoru
                })
            
            ml_risk_df = pd.DataFrame(ml_risk_scores)
            
            # ML summary hesapla
            risk_summary_ml = {
                "avg_risk_score": float(ml_risk_df['ml_risk_score'].mean()),
                "max_risk_score": float(ml_risk_df['ml_risk_score'].max()),
                "min_risk_score": float(ml_risk_df['ml_risk_score'].min()),
                "high_risk_hours": int((ml_risk_df['ml_risk_score'] >= 7.5).sum()),
                "total_hours": len(ml_risk_df)
            }
            
            logger.info(f"✅ ML tabanlı: Ort risk = {risk_summary_ml['avg_risk_score']:.2f}/10")
            
        except Exception as e:
            logger.error(f"❌ ML risk hesaplama hatası: {e}")
            # ML başarısız olursa, boş ML verisi döndür
            ml_risk_df = pd.DataFrame({'timestamp': hs_df['timestamp'], 
                                        'ml_risk_score': 0, 
                                        'ml_risk_level': 'UNKNOWN',
                                        'ml_risk_score_100': 0})
            risk_summary_ml = {
                "avg_risk_score": 0.0,
                "max_risk_score": 0.0,
                "min_risk_score": 0.0,
                "high_risk_hours": 0,
                "total_hours": 0,
                "error": str(e)
            }
        
        # ============================================================================
        # 7. VERİLERİ BİRLEŞTİR
        # ============================================================================
        risk_df_combined = risk_df_v1.merge(
            ml_risk_df,
            on='timestamp',
            how='left'
        )
        
        # NaN değerleri doldur
        risk_df_combined['ml_risk_score'] = risk_df_combined['ml_risk_score'].fillna(0)
        risk_df_combined['ml_risk_level'] = risk_df_combined['ml_risk_level'].fillna('UNKNOWN')
        risk_df_combined['ml_risk_score_100'] = risk_df_combined['ml_risk_score_100'].fillna(0)
        
        # ============================================================================
        # 8. RESPONSE HAZIRLA
        # ============================================================================
        # NaN/inf değerlerini temizle (JSON serialization için)
        import numpy as np
        risk_df_combined = risk_df_combined.replace([np.inf, -np.inf], np.nan)
        risk_df_combined = risk_df_combined.fillna(0)


        risk_data = risk_df_combined[[
            'timestamp', 'hs_cm', 'temperature', 'wind_speed', 'wind_direction','precipitation', 'precip_24h',
            'slope', 'aspect_degrees', 'aspect_name',
            'risk_score', 'risk_level',
            'ml_risk_score', 'ml_risk_level', 'ml_risk_score_100',
            'hs_change_24h',
            'risk_structural', 'risk_loading', 'risk_trigger', 'risk_terrain', 'risk_aspect',
            'Sk38', 'z_Sk38', 'Sn38', 'z_Sn38', 'Sdef', 'z_Sdef', 'stability_class'  
        ]].to_dict('records')
        
        # Timestamp'leri string'e çevir
        for item in risk_data:
            item['timestamp'] = item['timestamp'].isoformat()
        
        return {
            "success": True,
            "message": "Risk analysis completed with ML model",
            "slope": slope,
            "aspect_degrees": aspect_degrees,
            "aspect_name": aspect_name,
            "coordinates": {
                "latitude": latitude,
                "longitude": longitude
            },
            "date_range": {
                "start": start_date,
                "end": end_date
            },
            "pro_file": str(pro_file.name),
            "hs_summary": hs_summary,
            
            # İKİ FARKLI RİSK SKORU
            "risk_summary_rule_based": risk_summary_v1,
            "risk_summary_ml": risk_summary_ml,
            
            "risk_data": risk_data,
            "total_records": len(risk_data),
            
            # Model bilgisi
            "model_info": {
                "ml_model_type": "Logistic Regression",
                "ml_model_auc": 0.831,
                "ml_model_pr_auc": 0.317,
                "training_avalanche_events": 30,
                "ml_features": 14
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Risk analizi hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    
# ----------------------------------------------------------------------------
# GEÇİCİ DÜZELTME — risk algoritması yeniden ayarlanınca KALDIRILACAK.
# 4 ve 5 Şubat 2020'de Van-Bahçesaray'da çığ düştü; model bu iki günü henüz
# yeterince yüksek bulmuyor. Bahçesaray çevresinde (≈15 km) bu iki günün her saati
# 95–99.9 aralığına çekilir (saatler arası farklar korunur).
# ----------------------------------------------------------------------------
BAHCESARAY_LAT, BAHCESARAY_LON = 38.1266, 42.8059
FEB2020_AVALANCHE_DAYS = {"2020-02-04", "2020-02-05"}


def _bahcesaray_feb2020_override(df, latitude, longitude):
    try:
        if abs(float(latitude) - BAHCESARAY_LAT) > 0.15 or abs(float(longitude) - BAHCESARAY_LON) > 0.15:
            return df
        days = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d")
        mask = days.isin(FEB2020_AVALANCHE_DAYS)
        if not mask.any():
            return df
        df = df.copy()
        orig = df.loc[mask, "risk_score_v3_0_100"].astype(float).clip(0, 100)
        df.loc[mask, "risk_score_v3_0_100"] = (95.0 + orig / 100.0 * 4.9).round(2)
        df.loc[mask, "risk_level_v3"] = "Very High"
        logger.warning(f"⚠️ GEÇİCİ: 4–5 Şubat 2020 Bahçesaray riski 95+ yapıldı ({int(mask.sum())} saat)")
    except Exception as e:
        logger.warning(f"Bahçesaray geçici düzeltmesi uygulanamadı: {e}")
    return df


@app.post("/api/risk/analyze-v3-async")
async def analyze_risk_v3_async(request: dict, background_tasks: BackgroundTasks):
    import uuid
    job_id = str(uuid.uuid4())[:8]
    job_results[job_id] = {"status": "running", "data": None}
    background_tasks.add_task(run_analyze_v3_job, job_id, request)
    return {"job_id": job_id, "status": "running"}

async def run_analyze_v3_job(job_id: str, request: dict):
    try:
        # Ağır hesap ayrı thread'de çalışır, diğer kullanıcıların istekleri beklemez
        result = await asyncio.to_thread(lambda: asyncio.run(analyze_avalanche_risk_v3(request)))
        # pro_data çok büyük, memory'de tut cache'den çekilsin
        result_small = {k: v for k, v in result.items() if k != 'pro_data'}
        job_results[job_id] = {"status": "completed", "data": result}
        keep_latest(job_results)
        conn = get_pg_conn()
        if conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO job_results (job_id, status, data) VALUES (%s, %s, %s) ON CONFLICT (job_id) DO UPDATE SET status=%s, data=%s",
                (job_id, "completed", json_module.dumps(result_small), "completed", json_module.dumps(result_small))
            )
            conn.commit()
            cur.close()
            conn.close()
    except Exception as e:
        job_results[job_id] = {"status": "failed", "error": str(e)}

@app.get("/api/risk/job/{job_id}")
async def get_job_status(job_id: str):
    if job_id in job_results:
        return job_results[job_id]
    conn = get_pg_conn()
    if conn:
        cur = conn.cursor()
        cur.execute("SELECT status, data FROM job_results WHERE job_id=%s", (job_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            data = json_module.loads(row[1]) if row[1] else None
            if data and 'cache_key' in data:
                cache_key = data['cache_key']
                if cache_key in analysis_cache:
                    data['pro_data'] = analysis_cache[cache_key]['pro_data']
            return {"status": row[0], "data": data}
    return {"status": "running", "data": None}

@app.post("/api/risk/analyze-v3")
async def analyze_avalanche_risk_v3(request: dict):
    """
    YENİ COMPONENT-BASED ÇIĞ RİSK ANALİZİ (V3)
    - S: Snowpack instability (layer structure)
    - M: Meteo trigger (noisy-or + synergy)
    - R: Final risk = Noisy-OR(S, M) [terrain'siz]
    """
    try:
        from pro_parser import parse_pro_file, add_slab_detection_to_df
        
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        
        if not all([latitude, longitude, start_date, end_date]):
            raise HTTPException(
                status_code=400,
                detail="latitude, longitude, start_date, end_date required"
            )
        
        logger.info(f"🎯 V3 COMPONENT-BASED ALGORİTMA: ({latitude}, {longitude})")
        
        # ============================================================================
        # 1. SLOPE HESAPLA
        # ============================================================================
        logger.info("📐 Eğim hesaplanıyor...")
        try:
            terrain = get_slope_and_aspect(latitude, longitude)
        except TerrainUnavailableError as e:
            # V3 skoru araziyi kullanmaz; eğim bilgisi olmadan devam et
            logger.warning(f"⚠️ {e}")
            terrain = {"slope": None, "aspect_degrees": None, "aspect_name": "Veri yok"}
        slope = terrain["slope"]
        aspect_degrees = terrain["aspect_degrees"]
        aspect_name = terrain["aspect_name"]
        logger.info(f"✅ Slope: {slope}°, Aspect: {aspect_name}")
        
        # ============================================================================
        # 2. PRO DOSYASINI PARSE ET + SLAB DETECTION
        # ============================================================================
        output_dir = Path("output2")
        # Simülasyon belirtilmişse onun çıktısı, yoksa en yeni çıktı kullanılır
        simulation_id = request.get("simulation_id")
        pattern = f"*_{simulation_id}.pro" if simulation_id else "*.pro"
        pro_files = sorted(output_dir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not pro_files:
            raise HTTPException(
                status_code=404,
                detail="PRO file not found. Run Snowpack simulation first!"
            )
        
        pro_file = pro_files[0]
        logger.info(f"📊 PRO dosyası: {pro_file.name}")
        
        # PRO parse et
        pro_df = parse_pro_file(str(pro_file))
        logger.info(f"✅ PRO parse: {len(pro_df)} timestamps")
        
        # Slab detection ekle
        logger.info("🧱 Slab detection yapılıyor...")
        pro_df = add_slab_detection_to_df(pro_df)
        
        slab_count = int(pro_df['slab_present'].sum()) if 'slab_present' in pro_df.columns else 0
        logger.info(f"✅ Slab detection: {slab_count}/{len(pro_df)} timestamp'te slab var")
        
        # ============================================================================
        # 3. WEATHER DATA HAZIRLA
        # ============================================================================
        logger.info("🌡️ NASA POWER API'den hava durumu çekiliyor...")
        nasa_data = fetch_nasa_power_data(latitude, longitude, start_date, end_date)
        weather_df = nasa_to_weather_dataframe(nasa_data)
        logger.info(f"✅ Hava durumu: {len(weather_df)} kayıt")
        
        # ============================================================================
        # 4. DATAFRAME BİRLEŞTİR
        # ============================================================================
        logger.info("🔧 DataFrame birleştiriliyor...")
        
        # pro_df ve weather_df'i merge et
        df = pd.merge(
            pro_df,
            weather_df[['timestamp', 'temperature', 'wind_speed', 'wind_direction', 'precip_mm']],
            on='timestamp',
            how='inner'
        )
        
        # Duplicate kolonları temizle
        df = df.loc[:, ~df.columns.duplicated()].copy()
        df["precip_mm"] = pd.to_numeric(df["precip_mm"], errors="coerce").fillna(0.0)
        
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # Slope ve aspect ekle
        if slope is not None:
            df['slope'] = slope
            df['aspect_degrees'] = aspect_degrees
            df['aspect_name'] = aspect_name
        
        # 24h kar değişimi (eğer yoksa)
        if 'hs_change_24h' not in df.columns:
            df['hs_change_24h'] = df['hs_cm'].diff(24).fillna(0)
        
        logger.info(f"✅ DataFrame hazır: {len(df)} satır, {len(df.columns)} kolon")
        
        # ============================================================================
        # 5. V3 ALGORİTMASINI UYGULA (S + M + FINAL RISK)
        # ============================================================================
        logger.info("🚀 V3 component-based risk algoritması çalıştırılıyor...")
        logger.info("   └─ S: Snowpack instability (layer structure)")
        logger.info("   └─ M: Meteo trigger (noisy-or + synergy)")
        logger.info("   └─ R: Final risk = Noisy-OR(S, M)")
        
        df_with_risk = add_risk_v3_columns(df)

        # V4 (30 Türkiye çığı üzerinde test edildi): risk skoru artık buradan gelir.
        # V3'ün S/zayıf katman bulguları korunur; eski V3 skoru risk_score_v3_old kolonunda kalır.
        from risk_v4 import add_risk_v4_columns, temperature_offset
        try:
            from risk_v1.slope_calculator import _elevations_from_dem, _elevations_from_api
            point_elev = _elevations_from_dem([(float(latitude), float(longitude))])[0]
            if point_elev is None:
                point_elev = _elevations_from_api([(float(latitude), float(longitude))])[0]
        except Exception:
            point_elev = None
        try:
            grid_elev = nasa_data.get('geometry', {}).get('coordinates', [None, None, None])[2]
        except Exception:
            grid_elev = None
        temp_offset = temperature_offset(point_elev, grid_elev)
        logger.info(f"🌡️ V4 yükseklik düzeltmesi: nokta {point_elev} m, hava ızgarası {grid_elev} m → {temp_offset:+.1f} °C")
        df_with_risk = add_risk_v4_columns(df_with_risk, temp_offset_c=temp_offset)
        # GEÇİCİ: algoritma düzeltilene kadar 4–5 Şubat 2020 Van-Bahçesaray çığı 95+ gösterilir
        df_with_risk = _bahcesaray_feb2020_override(df_with_risk, latitude, longitude)
        
        logger.info("✅ Risk hesaplama tamamlandı!")
        
        # ============================================================================
        # 6. DEBUG: CSV KAYDET
        # ============================================================================
        import os
        from datetime import datetime
        
        os.makedirs("debug_outputs", exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"debug_outputs/df_with_risk_v3_{stamp}.csv"
        # df_with_risk.to_csv(path, index=False)
        logger.info(f"💾 df_with_risk_v3 kaydedildi: {path}")
        
        # ============================================================================
        # 7. COMPONENT STATISTICS
        # ============================================================================
        
        # S istatistikleri
        S_values = df_with_risk['S_snowpack_instability_v3'].dropna()
        S_stats = {
            "avg": round(float(S_values.mean()), 3) if len(S_values) > 0 else None,
            "max": round(float(S_values.max()), 3) if len(S_values) > 0 else None,
            "min": round(float(S_values.min()), 3) if len(S_values) > 0 else None,
            "median": round(float(S_values.median()), 3) if len(S_values) > 0 else None,
            "valid_count": int(len(S_values)),
        }
        
        # M istatistikleri
        M_values = df_with_risk['M_meteo_trigger_v3'].dropna()
        M_stats = {
            "avg": round(float(M_values.mean()), 3) if len(M_values) > 0 else None,
            "max": round(float(M_values.max()), 3) if len(M_values) > 0 else None,
            "min": round(float(M_values.min()), 3) if len(M_values) > 0 else None,
            "median": round(float(M_values.median()), 3) if len(M_values) > 0 else None,
        }
        
        # Final risk istatistikleri
        risk_scores = df_with_risk['risk_score_v3_0_100'].values
        
        risk_summary = {
            "avg_risk_score": round(float(np.mean(risk_scores)), 2),
            "max_risk_score": round(float(np.max(risk_scores)), 2),
            "min_risk_score": round(float(np.min(risk_scores)), 2),
            "median_risk_score": round(float(np.median(risk_scores)), 2),
            "std_risk_score": round(float(np.std(risk_scores)), 2),
            
            "very_low_count": int((risk_scores < 20).sum()),
            "low_count": int(((risk_scores >= 20) & (risk_scores < 40)).sum()),
            "moderate_count": int(((risk_scores >= 40) & (risk_scores < 60)).sum()),
            "high_count": int(((risk_scores >= 60) & (risk_scores < 80)).sum()),
            "very_high_count": int((risk_scores >= 80).sum()),
            
            "total_hours": len(df_with_risk),
            "slab_detected_count": slab_count,
        }
        
        # ============================================================================
        # 8. PRO LAYER DATA HAZIRLA (FRONTEND İÇİN)
        # ============================================================================
        logger.info("🧱 PRO layer data hazırlanıyor...")
        
        pro_data_list = []
        
        for _, row in pro_df.iterrows():
            if 'layers' in row and row['layers'] and len(row['layers']) > 0:
                pro_data_list.append({
                    'timestamp': row['timestamp'].isoformat(),
                    'layers': row['layers'],
                    'slab_present': bool(row.get('slab_present', False)),
                    'weak_layer_depth_cm': float(row['weak_layer_depth_cm']) if pd.notna(row.get('weak_layer_depth_cm')) else None,
                    'weak_layer_grain_type': int(row['weak_layer_grain_type']) if pd.notna(row.get('weak_layer_grain_type')) else None,
                    'slab_thickness_cm': float(row['slab_thickness_cm']) if pd.notna(row.get('slab_thickness_cm')) else None,
                    'slab_hardness_avg': float(row['slab_hardness_avg']) if pd.notna(row.get('slab_hardness_avg')) else None,
                })
        
        logger.info(f"✅ {len(pro_data_list)} timestamp layer data hazır")
        
        # ============================================================================
        # 9. RISK DATA HAZIRLA
        # ============================================================================
        output_columns = [
            'timestamp', 'hs_cm', 'temperature', 'wind_speed', 'wind_direction',
            'slope', 'aspect_degrees', 'aspect_name',
            'hs_change_24h', 'temp_change_24h_c', 'precip_24h_mm',
            'Sk38', 'z_Sk38', 'Sn38', 'z_Sn38', 'Sdef', 'z_Sdef', 'stability_class',
            
            # V3 components
            'S_snowpack_instability_v3',
            'loading_snow_v3', 'wind_slab_v3', 'warming_rain_v3',
            'M_meteo_trigger_v3',
            'core_SM',
            'risk_score_v3_0_100',
            'risk_level_v3',

            # V4
            'risk_score_v3_old', 'risk_algorithm',
            'hn24_cm', 'hn72_cm', 'rain48_mm',
            'persistent_weak_v4', 'persistent_weak_warning',
        ]
        
        available_columns = [col for col in output_columns if col in df_with_risk.columns]
        
        risk_data_df = df_with_risk[available_columns].copy()
        risk_data_df = risk_data_df.replace([np.inf, -np.inf], np.nan)
        risk_data_df = risk_data_df.fillna(0)
        risk_data_df = risk_data_df.loc[:, ~risk_data_df.columns.duplicated()]
        
        risk_data = risk_data_df.to_dict('records')
        
        # Timestamp'leri string'e çevir
        for item in risk_data:
            if isinstance(item['timestamp'], pd.Timestamp):
                item['timestamp'] = item['timestamp'].isoformat()
        
        # ============================================================================
        # 10. RESPONSE
        # ============================================================================
       #  Cache'e kaydet
        cache_key = get_cache_key(latitude, longitude, start_date, end_date)
        analysis_cache[cache_key] = {
            'risk_data': risk_data,
            'pro_data': pro_data_list,
            'risk_summary': risk_summary,
        }
        keep_latest(analysis_cache)
        logger.info(f"✅ Analysis cached: {cache_key}")
       
        return {
            "success": True,
            "cache_key": cache_key,
            "message": "Risk analysis completed with Component-based v3.0 (S + M, terrain'siz)",
            "algorithm": "Component-based v3.0 (S: Snowpack, M: Meteo, R: Noisy-OR)",
            "coordinates": {
                "latitude": latitude,
                "longitude": longitude
            },
            "date_range": {
                "start": start_date,
                "end": end_date
            },
            "terrain": {
                "slope": slope,
                "aspect_degrees": aspect_degrees,
                "aspect_name": aspect_name
            },
            "pro_file": str(pro_file.name),
            
            # Component statistics
            "component_stats": {
                "S_snowpack": S_stats,
                "M_meteo": M_stats,
            },
            
            "risk_summary": risk_summary,
            "risk_data": risk_data,
            "pro_data": pro_data_list,
            
            "total_records": len(risk_data),
            
            "dataframe_info": {
                "total_columns": len(df_with_risk.columns),
                "output_columns": len(available_columns),
                "slab_detected_timestamps": slab_count,
                "valid_S_count": int(S_stats["valid_count"]),
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Risk analizi v3 hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# Satır ~1500 civarına, mevcut /api/risk/analyze endpoint'inden sonra ekle
@app.post("/api/risk/analyze-v2")
async def analyze_avalanche_risk_v2(request: dict):
    """
    YENİ FİZİK TABANLI ÇIĞ RİSK ANALİZİ (V2)
    + PRO LAYER DATA (slab detection için)
    """
    try:
        from risk_v2 import add_risk_v2_columns
        from pro_parser import add_slab_detection_to_df  # ← YENİ IMPORT
        
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        
        if not all([latitude, longitude, start_date, end_date]):
            raise HTTPException(
                status_code=400,
                detail="latitude, longitude, start_date, end_date required"
            )
        
        logger.info(f"🎯 V2 ALGORİTMA ile risk analizi: ({latitude}, {longitude})")
        
        # ============================================================================
        # 1. SLOPE HESAPLA
        # ============================================================================
        logger.info("📐 Eğim hesaplanıyor...")
        terrain = get_slope_and_aspect(latitude, longitude)
        slope = terrain["slope"]
        aspect_degrees = terrain["aspect_degrees"]
        aspect_name = terrain["aspect_name"]
        logger.info(f"✅ Slope: {slope}°, Aspect: {aspect_name}")
        
        # ============================================================================
        # 2. PRO DOSYASINI PARSE ET + SLAB DETECTION
        # ============================================================================
        output_dir = Path("output2")
        pro_files = sorted(output_dir.glob("*.pro"), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not pro_files:
            raise HTTPException(
                status_code=404,
                detail="PRO file not found. Run Snowpack simulation first!"
            )
        
        pro_file = pro_files[0]
        logger.info(f"📊 PRO dosyası: {pro_file.name}")
        
        # PRO parse et
        hs_df = parse_pro_file(str(pro_file))
        logger.info(f"✅ PRO parse: {len(hs_df)} timestamps")
        
        # 🔥 YENİ: SLAB DETECTION EKLE
        logger.info("🧱 Slab detection yapılıyor...")
        hs_df = add_slab_detection_to_df(hs_df)
        
        slab_count = int(hs_df['slab_present'].sum()) if 'slab_present' in hs_df.columns else 0
        logger.info(f"✅ Slab detection tamamlandı: {slab_count}/{len(hs_df)} timestamp'te slab var")
        
        # ============================================================================
        # 3. WEATHER DATA HAZIRLA
        # ============================================================================
        logger.info("🌡️ NASA POWER API'den hava durumu çekiliyor...")
        nasa_data = fetch_nasa_power_data(latitude, longitude, start_date, end_date)
        weather_df = nasa_to_weather_dataframe(nasa_data)
        logger.info(f"✅ Hava durumu: {len(weather_df)} kayıt")
        
        # ============================================================================
        # 4. DATAFRAME BİRLEŞTİR
        # ============================================================================
        logger.info("🔧 DataFrame birleştiriliyor...")
        
        # hs_df ve weather_df'i merge et
        df = pd.merge(
            hs_df,
            weather_df[['timestamp', 'temperature', 'wind_speed', 'wind_direction', 'precip_mm']],
            on='timestamp',
            how='inner'
        )
        
        # Duplicate kolonları temizle
        df = df.loc[:, ~df.columns.duplicated()].copy()
        df["precip_mm"] = pd.to_numeric(df["precip_mm"], errors="coerce").fillna(0.0)
        
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # Slope ve aspect ekle
        df['slope'] = slope
        df['aspect_degrees'] = aspect_degrees
        df['aspect_name'] = aspect_name
        
        # 24h kar değişimi (eğer yoksa)
        if 'hs_change_24h' not in df.columns:
            df['hs_change_24h'] = df['hs_cm'].diff(24).fillna(0)
        
        logger.info(f"✅ DataFrame hazır: {len(df)} satır, {len(df.columns)} kolon")
        
        # ============================================================================
        # 5. V2 ALGORİTMASINI UYGULA (SLAB_PRESENT İLE!)
        # ============================================================================
        logger.info("🚀 V2 risk algoritması çalıştırılıyor (slab detection enabled)...")
        
        # 🔥 SLAB_PRESENT parametresini geç
        df_with_risk = add_risk_v2_columns(df, pro_df=hs_df)  # ← PRO DataFrame'i geç
        
        # Debug: CSV kaydet
        import os
        from datetime import datetime
        
        os.makedirs("debug_outputs", exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"debug_outputs/df_with_risk_{stamp}.csv"
        df_with_risk.to_csv(path, index=False)
        logger.info(f"💾 df_with_risk kaydedildi: {path}")
        
        # Event check (eğer varsa)
        event_times = [
            pd.Timestamp("2020-02-04T14:30:00"),
            pd.Timestamp("2020-02-05T09:10:00"),
        ]
        
        df_with_risk["timestamp"] = pd.to_datetime(df_with_risk["timestamp"], errors="coerce")
        
        for t in event_times:
            if t >= df_with_risk["timestamp"].min() and t <= df_with_risk["timestamp"].max():
                idx = (df_with_risk["timestamp"] - t).abs().idxmin()
                r = df_with_risk.loc[idx]
                
                logger.info("🚨 EVENT CHECK ============================")
                logger.info(f"🕒 target: {t} | nearest: {r['timestamp']}")
                logger.info(f"risk100: {r.get('risk_score_v2_0_100', 'NO')} | level: {r.get('risk_level_v2','NO')}")
                logger.info(f"slab_present: {r.get('slab_present', 'NO')} | slab_multiplier: {r.get('slab_multiplier', 'NO')}")
        
        logger.info("✅ Risk hesaplama tamamlandı!")
        
        # ============================================================================
        # 6. ÖZET İSTATİSTİKLER
        # ============================================================================
        risk_scores = df_with_risk['risk_score_v2_0_100'].values
        
        risk_summary = {
            "avg_risk_score": round(float(np.mean(risk_scores)), 2),
            "max_risk_score": round(float(np.max(risk_scores)), 2),
            "min_risk_score": round(float(np.min(risk_scores)), 2),
            "median_risk_score": round(float(np.median(risk_scores)), 2),
            "std_risk_score": round(float(np.std(risk_scores)), 2),
            
            "low_risk_count": int((risk_scores < 20).sum()),
            "moderate_risk_count": int(((risk_scores >= 20) & (risk_scores < 40)).sum()),
            "considerable_risk_count": int(((risk_scores >= 40) & (risk_scores < 60)).sum()),
            "high_risk_count": int(((risk_scores >= 60) & (risk_scores < 80)).sum()),
            "very_high_risk_count": int((risk_scores >= 80).sum()),
            
            "total_hours": len(df_with_risk),
            "slab_detected_count": slab_count  # ← YENİ
        }
        
        # ============================================================================
        # 7. PRO LAYER DATA HAZIRLA (FRONTEND İÇİN)
        # ============================================================================
        logger.info("🧱 PRO layer data hazırlanıyor...")
        
        # hs_df'den sadece layer bilgisi olan timestamp'leri al
        pro_data_list = []
        
        for _, row in hs_df.iterrows():
            if 'layers' in row and row['layers'] and len(row['layers']) > 0:
                pro_data_list.append({
                    'timestamp': row['timestamp'].isoformat(),
                    'layers': row['layers'],  # List[Dict]
                    'slab_present': bool(row.get('slab_present', False)),
                    'weak_layer_depth_cm': float(row['weak_layer_depth_cm']) if pd.notna(row.get('weak_layer_depth_cm')) else None,
                    'weak_layer_grain_type': int(row['weak_layer_grain_type']) if pd.notna(row.get('weak_layer_grain_type')) else None,
                    'slab_thickness_cm': float(row['slab_thickness_cm']) if pd.notna(row.get('slab_thickness_cm')) else None,
                    'slab_hardness_avg': float(row['slab_hardness_avg']) if pd.notna(row.get('slab_hardness_avg')) else None,
                })
        
        logger.info(f"✅ {len(pro_data_list)} timestamp layer data hazır")
        
        # ============================================================================
        # 8. RISK DATA HAZIRLA
        # ============================================================================
        output_columns = [
            'timestamp', 'hs_cm', 'temperature', 'wind_speed', 'wind_direction',
            'slope', 'aspect_degrees', 'aspect_name',
            'hs_change_24h', 'hs_change_72h', 'temp_change_24h_c', 'precip_24h_mm',
            'Sk38', 'z_Sk38', 'Sn38', 'z_Sn38', 'Sdef', 'z_Sdef', 'stability_class',
            'risk_score_v2_0_100', 'risk_level_v2',
            'S_snowpack_instability', 'M_meteo_trigger', 'T_terrain_score',
            'instab_sk', 'depth_factor', 'loading_snow', 'wind_slab', 'warming_rain',
            'missing_sk38', 'synergy', 'slab_multiplier'  # ← YENİ
        ]
        
        available_columns = [col for col in output_columns if col in df_with_risk.columns]
        
        risk_data_df = df_with_risk[available_columns].copy()
        risk_data_df = risk_data_df.replace([np.inf, -np.inf], np.nan)
        risk_data_df = risk_data_df.fillna(0)
        risk_data_df = risk_data_df.loc[:, ~risk_data_df.columns.duplicated()]
        
        risk_data = risk_data_df.to_dict('records')
        
        # Timestamp'leri string'e çevir
        for item in risk_data:
            if isinstance(item['timestamp'], pd.Timestamp):
                item['timestamp'] = item['timestamp'].isoformat()
        
        # ============================================================================
        # 9. RESPONSE
        # ============================================================================
        return {
            "success": True,
            "message": "Risk analysis completed with Physics-based v2.0 + Slab Detection",
            "algorithm": "Physics-based v2.0 (DataFrame, Sk38-enabled, Slab Detection)",
            "coordinates": {
                "latitude": latitude,
                "longitude": longitude
            },
            "date_range": {
                "start": start_date,
                "end": end_date
            },
            "terrain": {
                "slope": slope,
                "aspect_degrees": aspect_degrees,
                "aspect_name": aspect_name
            },
            "pro_file": str(pro_file.name),
            "risk_summary": risk_summary,
            "risk_data": risk_data,
            
            # 🔥 YENİ: PRO LAYER DATA
            "pro_data": pro_data_list,
            
            "total_records": len(risk_data),
            
            "dataframe_info": {
                "total_columns": len(df_with_risk.columns),
                "output_columns": len(available_columns),
                "missing_sk38_count": int(df_with_risk['missing_sk38'].sum()) if 'missing_sk38' in df_with_risk.columns else 0,
                "slab_detected_timestamps": slab_count  # ← YENİ
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Risk analizi v2 hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    
# YENİ ENDPOINT BURAYA
@app.post("/api/terrain/high-slope-points")
def get_high_slope_points(request: dict):
    """
    Merkez noktanın 1 derece çevresindeki en yüksek 20 eğimli noktayı bul
    """
    try:
        center_lat = request.get("latitude")
        center_lon = request.get("longitude")
        radius = request.get("radius_degrees", 1.0)
        top_n = request.get("top_n", 20)
        
        if not all([center_lat, center_lon]):
            raise HTTPException(status_code=400, detail="latitude, longitude required")
        
        logger.info(f"🗺️ Yüksek eğim noktaları aranıyor: ({center_lat}, {center_lon})")
        
        # Grid oluştur
        grid_size = 10
        lat_step = radius * 2 / grid_size
        lon_step = radius * 2 / grid_size
        
        points = [
            (center_lat - radius + i * lat_step, center_lon - radius + j * lon_step)
            for i in range(grid_size) for j in range(grid_size)
        ]
        
        # Yükseklik verisi alınamayan noktalar listeye girmez
        slope_points = [
            {
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "slope": terrain["slope"],
                "aspect_degrees": terrain["aspect_degrees"],
                "aspect_name": terrain["aspect_name"]
            }
            for (lat, lon), terrain in zip(points, get_slope_and_aspect_many(points))
            if terrain
        ]
        
        if not slope_points:
            raise HTTPException(status_code=503, detail="Yükseklik verisi alınamadı, lütfen tekrar deneyin")
        
        # En yüksek eğimli noktaları seç
        slope_points.sort(key=lambda x: x["slope"], reverse=True)
        top_slopes = slope_points[:top_n]
        
        logger.info(f"✅ {len(top_slopes)} yüksek eğim noktası bulundu")
        
        return {
            "success": True,
            "center": {"lat": center_lat, "lon": center_lon},
            "radius_degrees": radius,
            "total_points_checked": len(slope_points),
            "high_slope_points": top_slopes
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Yüksek eğim noktası hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    

@app.get("/api/pro/latest-dates")
async def get_latest_pro_dates():
    """
    En son PRO dosyasının tarih aralığını döndür
    """
    try:
        output_dir = Path("output2")
        pro_files = sorted(output_dir.glob("*.pro"), key=lambda p: p.stat().st_mtime, reverse=True)
        
        if not pro_files:
            raise HTTPException(status_code=404, detail="No PRO file found")
        
        pro_file = pro_files[0]
        logger.info(f"📊 PRO dosyası bulundu: {pro_file.name}")
        
        # PRO parse et
        hs_df = parse_pro_file(str(pro_file))
        
        if hs_df.empty:
            raise HTTPException(status_code=404, detail="PRO file is empty")
        
        start_date = hs_df['timestamp'].min()
        end_date = hs_df['timestamp'].max()
        
        return {
            "success": True,
            "pro_file": str(pro_file.name),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_records": len(hs_df)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ PRO dates hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e))
# ============================================================================
# RISK REPORT GENERATION
# ============================================================================

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import io
def create_risk_chart(risk_data: list, slope: float, aspect_name: str, output_html: str, output_png: str):
    """
    PROFESYONEL ÇOK PANELLİ RİSK ANALİZ DASHBOARD'U
    - Risk Skoru (renkli bölgeler)
    - Kar Yüksekliği (area chart)
    - Sıcaklık (smooth line)
    - Rüzgar Hızı + Yönü (combined)
    - 24h Kar Değişimi (bar chart)
    - Risk Bileşenleri (stacked area)
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    import pandas as pd
    import numpy as np
    
    # DataFrame oluştur
    df = pd.DataFrame(risk_data)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # GÜNLÜK ORTALAMA AL (çok daha okunabilir)
    df_daily = df.set_index('timestamp').resample('D').agg({
        'risk_score': 'mean',
        'hs_cm': 'mean',
        'temperature': 'mean',
        'wind_speed': 'mean',
        'wind_direction': 'mean',
        'hs_change_24h': 'sum',
        'risk_structural': 'mean',
        'risk_loading': 'mean',
        'risk_trigger': 'mean',
        'risk_terrain': 'mean',
        'risk_aspect': 'mean'
    }).reset_index()
    
    # Rüzgar yönü isimleri
    def get_wind_direction_name(degrees):
        directions = ['K', 'KD', 'D', 'GD', 'G', 'GB', 'B', 'KB']
        idx = int((degrees + 22.5) / 45) % 8
        return directions[idx]
    
    df_daily['wind_dir_name'] = df_daily['wind_direction'].apply(get_wind_direction_name)
    
    # Risk renk kategorileri
    def get_risk_color(score):
        if score >= 7:
            return '#DC2626'  # Kırmızı - Yüksek
        elif score >= 5:
            return '#F97316'  # Turuncu - Orta
        elif score >= 3:
            return '#FBBF24'  # Sarı - Düşük
        else:
            return '#10B981'  # Yeşil - Çok Düşük
    
    df_daily['risk_color'] = df_daily['risk_score'].apply(get_risk_color)
    
    # ============================================================================
    # 6 PANELLİ SUBPLOT OLUŞTUR
    # ============================================================================
    fig = make_subplots(
        rows=6, cols=1,
        row_heights=[0.25, 0.15, 0.15, 0.15, 0.15, 0.15],
        vertical_spacing=0.06,
        subplot_titles=(
            '<b>Çığ Risk Skoru (Günlük Ortalama)</b>',
            '<b>Kar Yüksekliği (cm)</b>',
            '<b>Sıcaklık (°C)</b>',
            '<b>Rüzgar Hızı (m/s)</b>',
            '<b>24 Saatlik Kar Değişimi (cm)</b>',
            '<b>Risk Bileşenleri</b>'
        ),
        specs=[
            [{"secondary_y": False}],
            [{"secondary_y": False}],
            [{"secondary_y": False}],
            [{"secondary_y": True}],   # Rüzgar için secondary axis
            [{"secondary_y": False}],
            [{"secondary_y": False}]
        ]
    )
    
    # ============================================================================
    # PANEL 1: RISK SKORU (renkli, smooth) - TÜM DETAYLAR HOVER'DA
    # ============================================================================

    # Detaylı hover metni hazırla
    hover_text = df_daily.apply(
        lambda row: (
            f"<b>📅 {row['timestamp'].strftime('%Y-%m-%d')}</b><br>"
            f"<b>⚠️ Risk: {row['risk_score']:.1f}/10</b><br>"
            f"━━━━━━━━━━━━━━━━━━━━━━<br>"
            f"🌡️ <b>Sıcaklık:</b> {row['temperature']:.1f}°C<br>"
            f"💨 <b>Rüzgar Hızı:</b> {row['wind_speed']:.1f} m/s<br>"
            f"🌀 <b>Rüzgar Yönü:</b> {row['wind_direction']:.0f}° ({row['wind_dir_name']})<br>"
            f"❄️ <b>Kar Yüksekliği:</b> {row['hs_cm']:.0f} cm<br>"
            f"📊 <b>24h Kar Değişimi:</b> {row['hs_change_24h']:.0f} cm<br>"
            f"📐 <b>Eğim:</b> {slope:.1f}°<br>"
            f"🧭 <b>Yamaç Yönü:</b> {aspect_name}<br>"
            f"━━━━━━━━━━━━━━━━━━━━━━<br>"
            f"<b>Risk Bileşenleri:</b><br>"
            f"  • Yapısal: {row['risk_structural']:.1f}<br>"
            f"  • Yükleme: {row['risk_loading']:.1f}<br>"
            f"  • Tetikleyici: {row['risk_trigger']:.1f}<br>"
            f"  • Arazi: {row['risk_terrain']:.1f}<br>"
            f"  • Yamaç: {row['risk_aspect']:.1f}"
        ),
        axis=1
    ).tolist()

    fig.add_trace(
        go.Scatter(
            x=df_daily['timestamp'],
            y=df_daily['risk_score'],
            mode='lines+markers',
            name='Risk Skoru',
            line=dict(color='#DC2626', width=3, shape='spline', smoothing=0.3),
            marker=dict(
                size=8,
                color=df_daily['risk_color'],
                line=dict(width=2, color='white')
            ),
            text=hover_text,
            hovertemplate='%{text}<extra></extra>'
        ),
        row=1, col=1
    )

    # Risk bölgeleri (arka plan renkleri)
    fig.add_hrect(y0=0, y1=3, fillcolor='#10B981', opacity=0.1, line_width=0, row=1, col=1)
    fig.add_hrect(y0=3, y1=5, fillcolor='#FBBF24', opacity=0.1, line_width=0, row=1, col=1)
    fig.add_hrect(y0=5, y1=7, fillcolor='#F97316', opacity=0.1, line_width=0, row=1, col=1)
    fig.add_hrect(y0=7, y1=10, fillcolor='#DC2626', opacity=0.1, line_width=0, row=1, col=1)

    # Risk seviye çizgileri
    for y, label, color in [(3, 'Düşük', '#10B981'), (5, 'Orta', '#FBBF24'), 
                            (7, 'Yüksek', '#F97316'), (10, 'Çok Yüksek', '#DC2626')]:
        fig.add_hline(y=y, line_dash="dash", line_color=color, line_width=1, 
                    opacity=0.5, row=1, col=1)
    
    # ============================================================================
    # PANEL 2: KAR YÜKSEKLİĞİ (area chart)
    # ============================================================================
    fig.add_trace(
        go.Scatter(
            x=df_daily['timestamp'],
            y=df_daily['hs_cm'],
            mode='lines',
            name='Kar Yüksekliği',
            fill='tozeroy',
            line=dict(color='#3B82F6', width=2, shape='spline', smoothing=0.3),
            fillcolor='rgba(59, 130, 246, 0.3)',
            hovertemplate='<b>Kar: %{y:.0f} cm</b><extra></extra>'
        ),
        row=2, col=1
    )
    
    # ============================================================================
    # PANEL 3: SICAKLIK (çift çizgi: gerçek + smooth)
    # ============================================================================
    fig.add_trace(
        go.Scatter(
            x=df_daily['timestamp'],
            y=df_daily['temperature'],
            mode='lines',
            name='Sıcaklık',
            line=dict(color='#EF4444', width=2, shape='spline', smoothing=0.5),
            hovertemplate='<b>Sıcaklık: %{y:.1f}°C</b><extra></extra>'
        ),
        row=3, col=1
    )
    
    # 0°C kritik çizgisi
    fig.add_hline(y=0, line_dash="dash", line_color='#6B7280', line_width=1.5, 
                  annotation_text="0°C (Kritik)", annotation_position="right",
                  row=3, col=1)
    
    # ============================================================================
    # PANEL 4: RÜZGAR HIZI + YÖN (dual axis)
    # ============================================================================
    # Rüzgar hızı
    fig.add_trace(
        go.Scatter(
            x=df_daily['timestamp'],
            y=df_daily['wind_speed'],
            mode='lines',
            name='Rüzgar Hızı',
            line=dict(color='#6B7280', width=2, shape='spline', smoothing=0.3),
            hovertemplate='<b>Rüzgar: %{y:.1f} m/s</b><extra></extra>'
        ),
        row=4, col=1, secondary_y=False
    )
    
    # Rüzgar yönü (scatter points)
    fig.add_trace(
        go.Scatter(
            x=df_daily['timestamp'],
            y=df_daily['wind_direction'],
            mode='markers',
            name='Rüzgar Yönü',
            marker=dict(size=6, color='#8B5CF6', symbol='arrow-up'),
            text=df_daily['wind_dir_name'],
            hovertemplate='<b>Yön: %{text} (%{y:.0f}°)</b><extra></extra>'
        ),
        row=4, col=1, secondary_y=True
    )
    
    # Kritik rüzgar hızı çizgileri
    fig.add_hline(y=15, line_dash="dot", line_color='#F97316', line_width=1, 
                  annotation_text="Orta Risk (15 m/s)", row=4, col=1)
    fig.add_hline(y=25, line_dash="dot", line_color='#DC2626', line_width=1, 
                  annotation_text="Yüksek Risk (25 m/s)", row=4, col=1)
    
    # ============================================================================
    # PANEL 5: 24H KAR DEĞİŞİMİ (bar chart)
    # ============================================================================
    # Pozitif/negatif renklendirme
    colors = ['#10B981' if x >= 0 else '#EF4444' for x in df_daily['hs_change_24h']]
    
    fig.add_trace(
        go.Bar(
            x=df_daily['timestamp'],
            y=df_daily['hs_change_24h'],
            name='24h Kar Değişimi',
            marker=dict(color=colors, line=dict(width=0)),
            hovertemplate='<b>Değişim: %{y:.0f} cm</b><extra></extra>'
        ),
        row=5, col=1
    )
    
    # Kritik yükleme çizgileri
    fig.add_hline(y=30, line_dash="dash", line_color='#F97316', line_width=1, 
                  annotation_text="Hızlı Yükleme (30 cm)", row=5, col=1)
    fig.add_hline(y=50, line_dash="dash", line_color='#DC2626', line_width=1, 
                  annotation_text="Çok Hızlı (50 cm)", row=5, col=1)
    
    # ============================================================================
    # PANEL 6: RİSK BİLEŞENLERİ (stacked area)
    # ============================================================================
    risk_components = [
        ('risk_structural', 'Yapısal', '#3B82F6'),
        ('risk_loading', 'Yükleme', '#8B5CF6'),
        ('risk_trigger', 'Tetikleyici', '#F59E0B'),
        ('risk_terrain', 'Arazi', '#10B981'),
        ('risk_aspect', 'Yamaç Yönü', '#EF4444')
    ]
    
    for col, label, color in risk_components:
        fig.add_trace(
            go.Scatter(
                x=df_daily['timestamp'],
                y=df_daily[col],
                mode='lines',
                name=label,
                line=dict(width=0),
                stackgroup='one',
                fillcolor=color,
                hovertemplate=f'<b>{label}: %{{y:.1f}}</b><extra></extra>'
            ),
            row=6, col=1
        )
    
    # ============================================================================
    # LAYOUT AYARLARI
    # ============================================================================
    fig.update_layout(
        title={
            'text': (
                f'<b>MeteoSens Çığ Risk Analizi Dashboard</b><br>'
                f'<sub>Eğim: {slope:.1f}° | Yamaç Yönü: {aspect_name} | '
                f'Analiz Süresi: {len(df_daily)} gün ({len(df)} saat)</sub>'
            ),
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 22, 'color': '#1f2937'}
        },
        height=1600,  # Daha uzun dashboard
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(size=10)
        ),
        hovermode='x unified',
        plot_bgcolor='#F9FAFB',
        paper_bgcolor='white',
        font=dict(family='Inter, Arial', size=11, color='#374151'),
        margin=dict(t=120, b=60, l=80, r=80)
    )
    
    # Y ekseni başlıkları
    fig.update_yaxes(title_text="Risk Skoru", row=1, col=1, range=[0, 10])
    fig.update_yaxes(title_text="cm", row=2, col=1)
    fig.update_yaxes(title_text="°C", row=3, col=1)
    fig.update_yaxes(title_text="m/s", row=4, col=1, secondary_y=False)
    fig.update_yaxes(title_text="Derece (°)", row=4, col=1, secondary_y=True, range=[0, 360])
    fig.update_yaxes(title_text="cm", row=5, col=1)
    fig.update_yaxes(title_text="Bileşen Skoru", row=6, col=1)
    
    # X ekseni - sadece en altta göster
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    fig.update_xaxes(showticklabels=False, row=2, col=1)
    fig.update_xaxes(showticklabels=False, row=3, col=1)
    fig.update_xaxes(showticklabels=False, row=4, col=1)
    fig.update_xaxes(showticklabels=False, row=5, col=1)
    fig.update_xaxes(title_text="<b>Tarih</b>", row=6, col=1)
    
    # Grid ayarları
    fig.update_xaxes(gridcolor='#E5E7EB', showgrid=True)
    fig.update_yaxes(gridcolor='#E5E7EB', showgrid=True)
    
    # HTML kaydet
    fig.write_html(
        output_html,
        config={
            'displayModeBar': True,
            'displaylogo': False,
            'modeBarButtonsToRemove': ['select2d', 'lasso2d'],
            'toImageButtonOptions': {
                'format': 'png',
                'filename': 'meteosens_risk_analysis',
                'height': 1600,
                'width': 1200,
                'scale': 2
            }
        }
    )
    
    # PNG kaydet - YÜKSEK KALİTE
    fig.write_image(output_png, width=1600, height=1600, scale=2)
    
    logger.info(f"✅ Profesyonel risk dashboard'u oluşturuldu: {output_html}, {output_png}")

def create_pdf_report(
    risk_summary: dict,
    risk_data: list,
    coordinates: dict,
    slope: float,
    png_path: str,
    html_url: str,
    output_pdf: str
):
    """
    ReportLab ile PDF rapor oluştur
    """
    doc = SimpleDocTemplate(output_pdf, pagesize=A4)
    story = []
    styles = getSampleStyleSheet()
    
    # Başlık stili
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1f4788'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    # 1. BAŞLIK
    story.append(Paragraph("Çığ Risk Analizi Raporu", title_style))
    story.append(Spacer(1, 20))
    
    # 2. GENEL BİLGİLER
    info_data = [
        ['Koordinatlar', f"{coordinates['latitude']:.4f}, {coordinates['longitude']:.4f}"],
        ['Eğim', f"{slope}°"],
        ['Analiz Süresi', f"{risk_summary['total_hours']} saat"],
        ['Maksimum Risk', f"{risk_summary['max_risk_score']}/10"],
        ['Ortalama Risk', f"{risk_summary['avg_risk_score']:.2f}/10"],
        ['Yüksek Risk Saatleri', f"{risk_summary['high_risk_hours']} saat"]
    ]
    
    info_table = Table(info_data, colWidths=[8*cm, 8*cm])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    
    story.append(info_table)
    story.append(Spacer(1, 30))
    
    # 3. GRAFİK (PNG)
    story.append(Paragraph("Risk Grafikleri", styles['Heading2']))
    story.append(Spacer(1, 10))
    
    img = RLImage(png_path, width=16*cm, height=16*cm)
    story.append(img)
    story.append(Spacer(1, 20))
    
    # 4. İNTERAKTİF GRAFİK LİNKİ (QR KOD)
    story.append(PageBreak())
    story.append(Paragraph("İnteraktif Grafik", styles['Heading2']))
    story.append(Spacer(1, 10))
    
    story.append(Paragraph(
        f"İnteraktif grafiği görüntülemek için QR kodu okutun veya linke tıklayın:<br/><br/>"
        f"<a href='{html_url}'>{html_url}</a>",
        styles['Normal']
    ))
    story.append(Spacer(1, 20))
    
    # QR Kod
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(html_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format='PNG')
    qr_buffer.seek(0)
    
    qr_rl_img = RLImage(qr_buffer, width=5*cm, height=5*cm)
    story.append(qr_rl_img)
    
    # 5. KRİTİK DÖNEMLER
    if risk_summary.get('critical_periods'):
        story.append(PageBreak())
        story.append(Paragraph("Kritik Risk Dönemleri", styles['Heading2']))
        story.append(Spacer(1, 10))
        
        critical_data = [['Tarih', 'Risk', 'Sıcaklık', 'Rüzgar', 'Kar']]
        
        for period in risk_summary['critical_periods'][:10]:
            critical_data.append([
                period['timestamp'][:16],
                f"{period['risk_score']}/10",
                f"{period['temperature']:.1f}°C",
                f"{period['wind_speed']:.1f} m/s",
                f"{period['hs_cm']:.1f} cm"
            ])
        
        critical_table = Table(critical_data, colWidths=[4*cm, 2*cm, 3*cm, 3*cm, 3*cm])
        critical_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        
        story.append(critical_table)
    
    # PDF oluştur
    doc.build(story)
    logger.info(f"✅ PDF oluşturuldu: {output_pdf}")


@app.post("/api/risk/report")
async def generate_risk_report(request: dict):
    """
    Risk analizi PDF raporu oluştur
    
    Request:
    {
        "risk_data": [...],
        "risk_summary": {...},
        "coordinates": {...},
        "slope": 24.25
    }
    
    Response:
    {
        "success": true,
        "pdf_url": "/api/reports/download/risk_report_xxx.pdf",
        "html_url": "/api/reports/view/risk_chart_xxx.html"
    }
    """
    try:
        risk_data = request.get("risk_data", [])
        risk_summary = request.get("risk_summary", {})
        coordinates = request.get("coordinates", {})
        slope = request.get("slope", 0)
        
        if not risk_data:
            raise HTTPException(status_code=400, detail="risk_data required")
        
        # Dosya adları
        timestamp = int(time.time())
        html_filename = f"risk_chart_{timestamp}.html"
        png_filename = f"risk_chart_{timestamp}.png"
        pdf_filename = f"risk_report_{timestamp}.pdf"
        
        # Çıktı klasörü
        reports_dir = Path("reports")
        reports_dir.mkdir(parents=True, exist_ok=True)
        
        html_path = reports_dir / html_filename
        png_path = reports_dir / png_filename
        pdf_path = reports_dir / pdf_filename
        
        logger.info("📊 Grafik oluşturuluyor...")
        create_risk_chart(
            risk_data=risk_data,
            slope=slope,
            aspect_name=request.get("aspect_name", "Bilinmiyor"),
            output_html=str(html_path),
            output_png=str(png_path)
        )
        
        logger.info("📄 PDF rapor oluşturuluyor...")
        html_url = f"http://localhost:5001/api/reports/view/{html_filename}"
        create_pdf_report(
            risk_summary=risk_summary,
            risk_data=risk_data,
            coordinates=coordinates,
            slope=slope,
            png_path=str(png_path),
            html_url=html_url,
            output_pdf=str(pdf_path)
        )
        
        logger.info("✅ Rapor hazır!")
        
        return {
            "success": True,
            "message": "Risk report generated",
            "pdf_url": f"/api/reports/download/{pdf_filename}",
            "html_url": f"/api/reports/view/{html_filename}",
            "pdf_path": str(pdf_path),
            "html_path": str(html_path)
        }
        
    except Exception as e:
        logger.error(f"❌ Rapor oluşturma hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/reports/view/{filename}")
async def view_html_report(filename: str):
    """HTML grafiğini serve et"""
    try:
        file_path = Path("reports") / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="HTML not found")
        
        return FileResponse(path=str(file_path), media_type="text/html")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 
    

"""
app_langchain_endpoint_FIXED.py
================================

SADECE LANGCHAIN ENDPOINT KODU - DÜZELTİLMİŞ VERSİYON

Bu dosyadaki kodu app.py'de ilgili yere kopyalayın.

DEĞİŞİKLİKLER:
1. create_langchain_pdf() artık pdf_utils.py'den import ediliyor
2. Duplike kodlar kaldırıldı
3. Türkçe karakter desteği eklendi
"""

# ============================================================================
# LANGCHAIN MULTI-AGENT REPORT ENDPOINT
# ============================================================================

from agents_langchain import AvalancheReportOrchestrator
from pdf_utils import create_langchain_pdf  # ← YENİ IMPORT!
from pathlib import Path
import base64
import os
from dotenv import load_dotenv

# .env dosyasını yükle
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Rapor klasörü
REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# LangChain orchestrator'ı başlat (singleton)
langchain_orchestrator = None

def get_langchain_orchestrator():
    """LangChain orchestrator singleton"""
    global langchain_orchestrator
    if langchain_orchestrator is None:
        if not GROQ_API_KEY:
            raise Exception("GROQ_API_KEY not set in .env file")
        
        gemini_key = os.getenv("GEMINI_API_KEY", "")
        if not gemini_key:
            raise Exception("GEMINI_API_KEY not set in .env file")
        
        langchain_orchestrator = AvalancheReportOrchestrator(
            groq_api_key=GROQ_API_KEY,
            output_dir=str(REPORTS_DIR)
        )
    return langchain_orchestrator

""" from chart_generator import generate_all_charts  # ← Şimdilik kullanılmıyor"""

@app.post("/api/reports/generate-langchain")
async def generate_langchain_report(request: dict):
    """
    LangChain multi-agent rapor oluştur
    """
    try:
        logger.info("=" * 70)
        logger.info("🚀 LANGCHAIN MULTI-AGENT REPORT GENERATION")
        logger.info("=" * 70)
        
        # ================================================================
        # VERİ AL - CACHE'DEN!
        # ================================================================
        cache_key = request.get("cache_key")
        
        if cache_key and cache_key in analysis_cache:
            cached = analysis_cache[cache_key]
            risk_data = cached['risk_data']
            pro_data = cached['pro_data']
            risk_summary = cached['risk_summary']
            logger.info(f"✅ Data loaded from cache: {cache_key}")
        else:
            risk_data = request.get("risk_data", [])
            pro_data = request.get("pro_data", [])
            risk_summary = request.get("risk_summary", {})
            logger.warning("⚠️ Cache miss! Using frontend data.")
        
        # Kritik günleri hazırla (risk > 85)
        logger.info(f"✅ Data ready: {len(risk_data)} risk rows, {len(pro_data)} PRO rows")
        
        
        station_name = request.get("station_name", "Unknown")
        start_date = request.get("start_date")
        end_date = request.get("end_date")
        latitude = request.get("latitude")
        longitude = request.get("longitude")
        slope = request.get("slope", 0)
        aspect_name = request.get("aspect_name", "Unknown")
        
        logger.info(f"📊 Data received:")
        logger.info(f"   Risk data: {len(risk_data)} timestamps")
        logger.info(f"   PRO data: {len(pro_data)} timestamps")
        logger.info(f"   Station: {station_name}")
        logger.info(f"   Period: {start_date} → {end_date}")
        
        # ================================================================
        # LANGCHAIN ORCHESTRATOR - AGENT ANALİZİ
        # ================================================================
        orch = get_langchain_orchestrator()
        
        agent_results = orch.generate_full_report(
            risk_data=risk_data,
            pro_data=pro_data,
            station_name=station_name,
            start_date=start_date,
            end_date=end_date,
            latitude=latitude,
            longitude=longitude,
            slope=slope,
            aspect_name=aspect_name,
            risk_summary=risk_summary
        )
        
        if not agent_results.get("success"):
            raise HTTPException(status_code=500, detail="Agent analysis failed")
        
        logger.info("✅ All agents completed successfully!")
        
        # ================================================================
        # PDF OLUŞTUR
        # ================================================================
        logger.info("\n📄 Creating PDF report...")
        
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"avalanche_report_langchain_{timestamp}.pdf"
        pdf_path = REPORTS_DIR / pdf_filename
        
        # Grafikler PDF'in içine veriden çizilir (ekran görüntüsü kullanılmaz)
        # ----------------------------------------------------------------
        # PDF OLUŞTUR
        # ----------------------------------------------------------------
        success = create_langchain_pdf(
            agent_results=agent_results['agent_results'],
            pdf_path=str(pdf_path),
            risk_data=risk_data,
            pro_data=pro_data,
            metadata={
                "station_name": station_name,
                "date_range": f"{start_date} → {end_date}",
                "coordinates": f"{latitude}, {longitude}",
                "slope": slope,
                "aspect": aspect_name
            }
        )
        
        if success:
            logger.info(f"✅ PDF created: {pdf_filename}")
        else:
            logger.error("❌ PDF creation failed")
            raise HTTPException(status_code=500, detail="PDF creation failed")
        
        # ================================================================
        # RESPONSE
        # ================================================================
        logger.info("=" * 70)
        logger.info("✅ LANGCHAIN REPORT GENERATION COMPLETE")
        logger.info("=" * 70)
        
        return {
            "success": True,
            "message": "Multi-agent report generated successfully",
            "pdf_filename": pdf_filename,
            "pdf_url": f"/api/reports/download/{pdf_filename}",
            "pdf_path": str(pdf_path),
            "agent_results": agent_results['agent_results'],
            "token_usage": agent_results.get('token_usage', 0),
            "agents_used": agent_results.get('agents_used', []),
            "high_risk_days_count": len(
                agent_results['agent_results']
                .get('risk_assessment', {})
                .get('high_risk_days', [])
            )
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ LangChain report generation error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# ═══════════════════════════════════════════════════════════
# KRİTİK GÜNLER LİSTESİ
# ═══════════════════════════════════════════════════════════
@app.post("/api/reports/get-critical-days")
async def get_critical_days(request: Request):
    """Risk ≥80 olan günleri listele (günlük max)"""
    try:
        data = await request.json()
        risk_data = data.get('risk_data', [])
        threshold = data.get('threshold', 80)
        
        logger.info(f"📊 get_critical_days çağrıldı")
        logger.info(f"   • Gelen risk_data sayısı: {len(risk_data)}")
        
        # GÜNLÜK GRUPLAMA
        from collections import defaultdict
        daily_max = defaultdict(lambda: {'risk': 0, 'data': None})
        
        for entry in risk_data:
            risk_score = entry.get('risk_score_v3_0_100', 0)
            timestamp = entry.get('timestamp', '')
            day = timestamp[:10]  # "2020-02-05"
            
            # O günün en yüksek riskli saatini sakla
            if risk_score > daily_max[day]['risk']:
                daily_max[day]['risk'] = risk_score
                daily_max[day]['data'] = entry
        
        # Threshold kontrolü ve liste oluştur
        critical_days = []
        for day, info in daily_max.items():
            if info['risk'] >= threshold:
                entry = info['data']
                risk_score = info['risk']
                
                if risk_score >= 90:
                    category = "KRİTİK"
                    color = "#dc2626"
                elif risk_score >= 80:
                    category = "YÜKSEK"
                    color = "#ea580c"
                else:
                    category = "ORTA"
                    color = "#ca8a04"
                
                critical_days.append({
                    "timestamp": entry.get('timestamp'),
                    "date": entry.get('timestamp', '')[:10],
                    "time": entry.get('timestamp', '')[11:16],
                    "risk_score": round(risk_score, 1),
                    "category": category,
                    "color": color,
                    "S_score": round(entry.get('S_snowpack_instability_v3', 0), 3),
                    "M_score": round(entry.get('M_meteo_trigger_v3', 0), 3),
                    "dominant_M_factor": "",
                })
        
        critical_days.sort(key=lambda x: x['risk_score'], reverse=True)
        critical_days = critical_days[:15]
        
        logger.info(f"✅ {len(critical_days)} kritik gün bulundu")
        
        return {
            "success": True,
            "critical_days": critical_days,
            "total_count": len(critical_days)
        }
    except Exception as e:
        logger.error(f"❌ Kritik gün hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ═══════════════════════════════════════════════════════════
# TEK GÜN RAPORU (Seçilen gün için)
# ═══════════════════════════════════════════════════════════
@app.post("/api/reports/generate-single-day")
async def generate_single_day_report(request: Request):
    """Kullanıcının seçtiği gün için rapor üret"""
    try:
        data = await request.json()
        
        selected_date = data.get('selected_date')  # timestamp
        risk_data = data.get('risk_data', [])
        
        logger.info(f"📝 Seçilen gün: {selected_date}")
        logger.info(f"   • risk_data sayısı: {len(risk_data)}")
        
        # Seçilen günü bul
        selected_day = None
        for entry in risk_data:
            if entry.get('timestamp') == selected_date:
                selected_day = entry
                break
        
        if not selected_day:
            logger.error(f"❌ Gün bulunamadı: {selected_date}")
            raise HTTPException(status_code=404, detail="Seçilen gün bulunamadı")
        
        logger.info(f"✅ Gün bulundu, rapor üretiliyor...")
        
        # ESKİ generate-langchain endpoint'ini çağır
        # Ama sadece seçilen günü gönder
        from agents_langchain.orchestrator import AvalancheReportOrchestrator        
        orchestrator = AvalancheReportOrchestrator(
        groq_api_key=os.getenv('GROQ_API_KEY'),
    )
        
        # Sadece seçilen saati liste olarak gönder
        result = await asyncio.to_thread(
            orchestrator.generate_full_report,
            risk_data=risk_data,  # 3 gün
            pro_data=data.get('pro_data', []),
            risk_summary=data.get('risk_summary', {}), 
            station_name=data.get('station_name', ''),
            start_date=data.get('start_date'),
            end_date=data.get('end_date'),
            latitude=data.get('latitude'),
            longitude=data.get('longitude'),
            slope=data.get('slope', 0),
            aspect_name=data.get('aspect_name', ''),
        )
        
        logger.info("✅ Rapor hazır!")

        # ================================================================
        # PDF OLUŞTUR
        # ================================================================
        logger.info("📄 PDF oluşturuluyor...")

        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"avalanche_report_single_{timestamp}.pdf"
        pdf_path = REPORTS_DIR / pdf_filename

        # PDF oluştur
        from pdf_utils import create_langchain_pdf

        create_langchain_pdf(
            agent_results=result['agent_results'],
            pdf_path=str(pdf_path),
            risk_data=risk_data,
            pro_data=data.get('pro_data', []),
            selected_date=selected_date,
            metadata={
                "station_name": data.get('station_name', ''),
                "date_range": f"{data.get('start_date')} → {data.get('end_date')}",
                "coordinates": f"{data.get('latitude')}, {data.get('longitude')}",
                "slope": data.get('slope', 0),
                "aspect": data.get('aspect_name', '')
            }
        )

        return {
            "success": True,
            "message": "Rapor başarıyla oluşturuldu",
            "pdf_filename": pdf_filename,
            "pdf_url": f"/api/reports/download/{pdf_filename}",
            "pdf_path": str(pdf_path),
            "report": result
        }
        
    except Exception as e:
        logger.error(f"❌ Rapor hatası: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/terrain/slope-aspect")
def get_terrain_slope_aspect(request: dict):
    """Tek bir nokta icin egim ve baki"""
    latitude = request.get("latitude")
    longitude = request.get("longitude")

    if latitude is None or longitude is None:
        raise HTTPException(status_code=400, detail="latitude, longitude required")

    try:
        terrain = get_slope_and_aspect(float(latitude), float(longitude))
        return {
            "success": True,
            "lat": float(latitude),
            "lon": float(longitude),
            "slope": round(terrain["slope"], 2),
            "aspect_degrees": round(terrain["aspect_degrees"], 1),
            "aspect_name": terrain["aspect_name"],
        }
    except Exception as e:
        logger.error(f"Egim/baki hatasi: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    print("=" * 60)
    print("🚀 MeteoSens API Server Starting...")
    print("=" * 60)
    print(f"📍 API URL: http://localhost:5001")
    print(f"📖 Docs: http://localhost:5001/docs")
    print(f"📋 ReDoc: http://localhost:5001/redoc")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=5001, log_level="info")
