"""
İlk Kurulum Scripti
- Eski verileri tek seferde backfill eder
- 5 dakikada bir veri
- Yeni logger formatını destekler
- Geçersiz değerleri handle eder
"""

import re
import time
import sqlite3
from io import StringIO
from datetime import datetime, timedelta

import requests
import pandas as pd
import numpy as np

# ==============================
# AYARLAR
# ==============================
BASE_LOG_URL = "http://178.242.126.254:8081/sdcard/LOG"
DB_PATH = "sensordb.sqlite"

# ✅ YENİ: Güncel başlangıç noktası
INITIAL_FOLDER = "20251205"
INITIAL_FILE = "L8377545.CSV"

REQUEST_TIMEOUT = 5
RETRY_COUNT = 3
GMT_OFFSET_HOURS = 2  # logger saati sistemden 2 saat GERİ
FILE_STEP = 5  # ✅ DEĞİŞTİ: 10 → 5 (5 dakikada bir)

# Backfill modunda kullanılacak limit
BACKFILL_MAX_CONSECUTIVE_UNREADABLE = 288  # 5dk * 288 = 24 saat

# ==============================
# VERİ TEMİZLEME
# ==============================

def clean_numeric_value(value):
    """Geçersiz değerleri temizler"""
    if pd.isna(value):
        return None
    
    if isinstance(value, (int, float)):
        if np.isnan(value) or np.isinf(value):
            return None
        return float(value)
    
    value_str = str(value).strip()
    
    if value_str in ['-', '', 'NaN', 'nan', 'NA', 'null', 'None']:
        return None
    
    try:
        value_str = value_str.replace(',', '.')
        num = float(value_str)
        
        if np.isnan(num) or np.isinf(num):
            return None
            
        return num
    except (ValueError, TypeError):
        return None

# ==============================
# LOG / PROGRESS
# ==============================

def set_status(msg: str):
    print(msg, flush=True)

def log_debug(msg: str):
    set_status(msg)

def format_folder_date(date_folder: str) -> str:
    """'20251205' → '05/12/2025'"""
    if len(date_folder) != 8:
        return date_folder
    return f"{date_folder[6:8]}/{date_folder[4:6]}/{date_folder[0:4]}"

def increment_folder_date(date_folder: str) -> str:
    """'20251205' → '20251206'"""
    dt = datetime.strptime(date_folder, "%Y%m%d")
    dt = dt + timedelta(days=1)
    return dt.strftime("%Y%m%d")

# ==============================
# DB FONKSİYONLARI
# ==============================

def get_db_connection():
    import os
    base_dir = os.path.dirname(__file__) if '__file__' in globals() else os.getcwd()
    db_path = os.path.join(base_dir, DB_PATH)
    
    conn = sqlite3.connect(
        db_path,
        detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        check_same_thread=False,
    )
    return conn

def init_db(conn):
    """Tablo yoksa oluştur, eksik sütunları ekle"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_local TEXT,
            temperature REAL,
            rel_humidity REAL,
            abs_air_pressure REAL,
            wind_speed REAL,
            wind_direction REAL,
            precip_intensity REAL,
            snow_status TEXT,
            snow_depth_mm REAL,
            snow_depth_cm REAL,
            precip_type_code REAL,
            precip_type TEXT,
            radiation REAL,
            shm_block_temp REAL,
            shm_ambient_temp REAL,
            voltage REAL,
            current REAL,
            power REAL,
            signal_status REAL,
            datafile_status INTEGER,
            ts_utc TEXT,
            date_folder TEXT,
            file_name TEXT,
            file_url TEXT,
            line_index INTEGER,
            depth_5_00m REAL,
            depth_4_75m REAL,
            depth_4_50m REAL,
            depth_4_25m REAL,
            depth_4_00m REAL,
            depth_3_75m REAL,
            depth_3_50m REAL,
            depth_3_25m REAL,
            depth_3_00m REAL,
            depth_2_75m REAL,
            depth_2_50m REAL,
            depth_2_25m REAL,
            depth_2_00m REAL,
            depth_1_75m REAL,
            depth_1_50m REAL,
            depth_1_25m REAL,
            depth_1_00m REAL,
            depth_0_75m REAL,
            depth_0_50m REAL,
            depth_0_25m REAL,
            depth_0_00m REAL,
            soil_0_00m REAL,
            soil_0_25cm REAL
        );
        """
    )
    conn.commit()
    
    # Eksik sütunları ekle
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(measurements);")
    existing_cols = [row[1] for row in cur.fetchall()]
    
    new_cols = [
        "voltage", "current", "power", "signal_status",
        "soil_0_00m", "soil_0_25cm"
    ]
    
    for col in new_cols:
        if col not in existing_cols:
            try:
                cur.execute(f'ALTER TABLE measurements ADD COLUMN {col} REAL;')
                log_debug(f"✅ Sütun eklendi: {col}")
            except Exception as e:
                log_debug(f"⚠️  {col} eklenemedi: {e}")
    
    conn.commit()

def get_last_real_data_state(conn):
    """Son gerçek veri kaydını döner"""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT file_name, date_folder, ts_utc
        FROM measurements
        WHERE datafile_status = 1
          AND ts_utc IS NOT NULL
        ORDER BY ts_utc DESC
        LIMIT 1;
        """
    )
    row = cur.fetchone()
    if not row:
        return None, None, None
    
    file_name, date_folder, ts_str = row
    try:
        ts = datetime.fromisoformat(ts_str.replace("T", " "))
    except Exception:
        ts = None
    
    return file_name, date_folder, ts

# ==============================
# DOSYA İŞLEMLERİ
# ==============================

def filename_to_num(fname: str) -> int:
    """'L8377545.CSV' → 8377545"""
    m = re.search(r"L(\d+)\.CSV", fname, re.IGNORECASE)
    if not m:
        raise ValueError(f"Geçersiz dosya adı: {fname}")
    return int(m.group(1))

def num_to_filename(num: int) -> str:
    """8377545 → 'L8377545.CSV'"""
    return f"L{num:07d}.CSV"

def download_file_with_retries(url: str, date_folder: str, file_name: str) -> str | None:
    """Dosyayı retry ile indir"""
    date_str = format_folder_date(date_folder)
    
    for attempt in range(1, RETRY_COUNT + 1):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            
            if resp.status_code == 200 and len(resp.content) > 0:
                if "<html" not in resp.text.lower()[:200]:
                    log_debug(f"✓ {file_name} indirildi ({len(resp.content)} bytes)")
                    return resp.text
        
        except Exception as e:
            if attempt == RETRY_COUNT:
                log_debug(f"✗ {file_name} hata: {e}")
        
        if attempt < RETRY_COUNT:
            time.sleep(1)
    
    return None

# ==============================
# CSV PARSE
# ==============================

def parse_csv_to_df(csv_text: str,
                    date_folder: str,
                    file_name: str,
                    file_url: str) -> pd.DataFrame:
    """CSV'yi DataFrame'e parse eder"""
    
    try:
        df_raw = pd.read_csv(
            StringIO(csv_text),
            sep=";",
            decimal=",",
            engine="python",
            na_values=['-', '', 'NaN', 'nan', 'NA', 'null', 'NOANSW', 'noansw'],  # ✅ NOANSW eklendi
            keep_default_na=True
        )
        
        df_raw.columns = [str(c).strip() for c in df_raw.columns]
        
        # Timestamp parse - GÜN/AY/YIL formatı için
        ts_utc = None
        if "TIMESTAMP" in df_raw.columns:
            # 08/12/2025 18:15:00 formatını parse et
            ts_utc = pd.to_datetime(df_raw["TIMESTAMP"], format='%d/%m/%Y %H:%M:%S', errors="coerce")
            log_debug(f"[CSV] Timestamp parse: {len(ts_utc.dropna())}/{len(ts_utc)} satır başarılı")
        else:
            ts_utc = pd.to_datetime(df_raw.iloc[:, 0], errors="coerce", dayfirst=True)
        
        # Timestamp kontrolü
        if ts_utc is None or ts_utc.isna().all():
            log_debug(f"⚠️  {file_name} - Timestamp parse edilemedi!")
            return pd.DataFrame()
        
        ts_local = ts_utc + pd.to_timedelta(GMT_OFFSET_HOURS, unit="h")
        
        def get_col(name):
            return df_raw[name] if name in df_raw.columns else pd.Series([pd.NA] * len(df_raw))
        
        # ✅ YENİ SÜTUN MAPLEME
        out = pd.DataFrame({
            "ts_local": ts_local.astype(str),
            "ts_utc": ts_utc.astype(str),
            
            # Ana meteorolojik veriler (YENİ İSİMLER)
            "temperature": get_col("tepe_sicaklik"),
            "rel_humidity": get_col("nem"),
            "abs_air_pressure": get_col("basinc"),
            "wind_speed": get_col("ruzgar_hizi"),
            "wind_direction": get_col("ruzgar_yonu"),
            "precip_intensity": get_col("yagis_miktari"),
            "precip_type_code": get_col("yagis_tipi"),
            "radiation": get_col("radyasyon"),
            
            # Kar verileri
            "snow_status": get_col("kar_durumu"),
            "snow_depth_mm": get_col("kar_yuk_mm"),
            "snow_depth_cm": get_col("kar_yuk_cm"),
            
            # Sensör sıcaklıkları
            "shm_block_temp": get_col("sensor_sicaklik"),
            "shm_ambient_temp": get_col("ortam_sicaklik"),
            
            # Güç verileri
            "voltage": get_col("voltaj"),
            "current": get_col("akim"),
            "power": get_col("guc"),
            "signal_status": get_col("sinyal_durum"),
            
            # Derinlik sensörleri
            "depth_5_00m": get_col("5metre"),
            "depth_4_75m": get_col("4_75metre"),
            "depth_4_50m": get_col("4_5metre"),
            "depth_4_25m": get_col("4_25_metre"),
            "depth_4_00m": get_col("4_metre"),
            "depth_3_75m": get_col("3_75_metre"),
            "depth_3_50m": get_col("3_5_metre"),
            "depth_3_25m": get_col("3_25_metre"),
            "depth_3_00m": get_col("3_metre"),
            "depth_2_75m": get_col("2_75_metre"),
            "depth_2_50m": get_col("2_5_metre"),
            "depth_2_25m": get_col("2.25_metre"),
            "depth_2_00m": get_col("2_metre"),
            "depth_1_75m": get_col("1.75_metre"),
            "depth_1_50m": get_col("1_5_metre"),
            "depth_1_25m": get_col("1_25_metre"),
            "depth_1_00m": get_col("1_metre"),
            "depth_0_75m": get_col("0_75_metre"),
            "depth_0_50m": get_col("0.5_metre"),
            "depth_0_25m": get_col("0.25_metre"),
            "depth_0_00m": get_col("0_metre"),
            
            # Toprak sensörleri
            "soil_0_00m": get_col("0_metre_toprak_"),
            "soil_0_25cm": get_col("0_25_cm_toprak"),
            
            # Metadata
            "datafile_status": [1] * len(df_raw),
            "date_folder": date_folder,
            "file_name": file_name,
            "file_url": file_url,
            "line_index": range(len(df_raw)),
        })
        
        # ✅ Precip type mapping
        def map_precip(code):
            if pd.isna(code):
                return "Bilinmiyor"
            try:
                c = int(float(code))
                if c == 0: return "Yok"
                elif c == 60: return "Yağmur"
                elif c == 70: return "Kar"
                else: return f"Diğer ({c})"
            except:
                return "Bilinmiyor"
        
        out["precip_type"] = out["precip_type_code"].apply(map_precip)
        
        # ✅ Sayısal sütunları temizle
        numeric_columns = [
            'temperature', 'rel_humidity', 'abs_air_pressure', 'wind_speed', 'wind_direction',
            'precip_intensity', 'precip_type_code', 'radiation', 'snow_depth_mm', 'snow_depth_cm',
            'shm_block_temp', 'shm_ambient_temp', 'voltage', 'current', 'power', 'signal_status',
            'depth_5_00m', 'depth_4_75m', 'depth_4_50m', 'depth_4_25m', 'depth_4_00m',
            'depth_3_75m', 'depth_3_50m', 'depth_3_25m', 'depth_3_00m', 'depth_2_75m',
            'depth_2_50m', 'depth_2_25m', 'depth_2_00m', 'depth_1_75m', 'depth_1_50m',
            'depth_1_25m', 'depth_1_00m', 'depth_0_75m', 'depth_0_50m', 'depth_0_25m',
            'depth_0_00m', 'soil_0_00m', 'soil_0_25cm'
        ]
        
        for col in numeric_columns:
            if col in out.columns:
                out[col] = out[col].apply(clean_numeric_value)
        
        return out
        
    except Exception as e:
        log_debug(f"⚠️  CSV parse hatası ({file_name}): {e}")
        return pd.DataFrame()

def store_df(conn, df: pd.DataFrame):
    """DataFrame'i DB'ye yaz"""
    if df.empty:
        return
    df.to_sql("measurements", conn, if_exists="append", index=False)

# ==============================
# BACKFILL
# ==============================

def backfill_from_server(conn):
    """Sunucudan eksik verileri doldur"""
    
    # Son durum
    last_file, last_folder, last_ts = get_last_real_data_state(conn)
    
    if last_file:
        base_num = filename_to_num(last_file)
        next_num = base_num + FILE_STEP
        current_folder = last_folder or INITIAL_FOLDER
        log_debug(f"📊 Son dosya: {last_file}, devam ediliyor...")
    else:
        next_num = filename_to_num(INITIAL_FILE)
        current_folder = INITIAL_FOLDER
        log_debug(f"📊 İlk kurulum: {INITIAL_FILE} ile başlanıyor...")
    
    consecutive_fails = 0
    files_processed = 0
    
    now_logger = datetime.now() - timedelta(hours=GMT_OFFSET_HOURS)
    
    while consecutive_fails < BACKFILL_MAX_CONSECUTIVE_UNREADABLE:
        file_name = num_to_filename(next_num)
        url = f"{BASE_LOG_URL}/{current_folder}/{file_name}"
        
        # Dosyayı çek
        csv_text = download_file_with_retries(url, current_folder, file_name)
        
        # Yoksa bir sonraki güne bak
        if csv_text is None:
            next_folder = increment_folder_date(current_folder)
            alt_url = f"{BASE_LOG_URL}/{next_folder}/{file_name}"
            csv_text = download_file_with_retries(alt_url, next_folder, file_name)
            
            if csv_text:
                current_folder = next_folder
                url = alt_url
            else:
                consecutive_fails += 1
                
                # Gelecek kontrolü
                if last_ts:
                    file_diff = next_num - (filename_to_num(last_file) if last_file else filename_to_num(INITIAL_FILE))
                    theoretical_time = last_ts + timedelta(minutes=file_diff)
                    
                    if theoretical_time > now_logger:
                        log_debug(f"⚠️  {file_name} henüz oluşturulmamış, backfill durdu")
                        break
                
                next_num += FILE_STEP
                continue
        
        # Parse ve kaydet
        consecutive_fails = 0
        df = parse_csv_to_df(csv_text, current_folder, file_name, url)
        
        if df.empty:
            log_debug(f"⚠️  {file_name} parse edilemedi")
            next_num += FILE_STEP
            continue
        
        # Gelecek kontrolü
        if "ts_utc" in df.columns:
            ts_series = pd.to_datetime(df["ts_utc"], errors="coerce").dropna()
            if len(ts_series) > 0 and ts_series.max() > now_logger:
                log_debug(f"⚠️  {file_name} gelecek verisi, durduruluyor")
                break
        
        store_df(conn, df)
        conn.commit()
        
        files_processed += 1
        next_num += FILE_STEP
        
        if files_processed % 50 == 0:
            log_debug(f"  📥 {files_processed} dosya işlendi...")
    
    log_debug(f"✅ Backfill tamamlandı: {files_processed} dosya eklendi")

# ==============================
# MAIN
# ==============================

def main():
    log_debug("=" * 60)
    log_debug("🚀 MeteoSens İlk Kurulum")
    log_debug("=" * 60)
    
    conn = get_db_connection()
    init_db(conn)
    
    # Mevcut veri kontrolü
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM measurements;")
    total_rows = cur.fetchone()[0] or 0
    
    if total_rows > 0:
        log_debug(f"⚠️  Veritabanında {total_rows} satır var, devam ediliyor...")
    else:
        log_debug("📊 Veritabanı boş, backfill başlatılıyor...")
    
    try:
        backfill_from_server(conn)
        log_debug("✅ İşlem tamamlandı")
    except Exception as e:
        log_debug(f"❌ Hata: {e}")
    finally:
        conn.close()
        log_debug("🔒 Veritabanı bağlantısı kapatıldı")

if __name__ == "__main__":
    main()