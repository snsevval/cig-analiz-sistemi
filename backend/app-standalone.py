

import re
import time
import sqlite3
from io import StringIO
from datetime import datetime, timedelta
from typing import Optional, Tuple

import requests
import pandas as pd
import numpy as np

# ==============================
# AYARLAR
# ==============================
BASE_LOG_URL = "http://178.242.126.254:8081/sdcard/LOG"

# Database seçimi (SQLite veya PostgreSQL)
USE_POSTGRESQL = False  # False = SQLite, True = PostgreSQL

# SQLite ayarları
SQLITE_DB_PATH = "sensordb.sqlite"

# PostgreSQL ayarları (USE_POSTGRESQL=True ise)
PG_HOST = "localhost"
PG_DATABASE = "meteosens"
PG_USER = "postgres"
PG_PASSWORD = "your_password"
PG_PORT = 5432

# Datalogger ayarları
INITIAL_FOLDER = "20251205" 
INITIAL_FILE = "L8377545.CSV"  
REQUEST_TIMEOUT = 5
RETRY_COUNT = 3
GMT_OFFSET_HOURS = 2  # Logger saati sistem saatinden 2 saat geri
FILE_STEP = 5  # ✅ DEĞİŞTİ: 10 → 5 (5 dakikada bir)

# Backfill ayarları
BACKFILL_GAP_THRESHOLD_MINUTES = 15  
MAX_CONSECUTIVE_UNREADABLE = 1440  # Normal modda maksimum ardışık başarısız dosya

BACKEND_NOTIFY_URL = "http://localhost:5001/api/notify-update"


# ==============================
# VERİ TEMİZLEME FONKSİYONLARI
# ==============================

def clean_numeric_value(value):
    """
    Geçersiz değerleri temizler: '-', 'NaN', boş string → None
    Sayısal değerleri float'a çevirir
    """
    if pd.isna(value):
        return None
    
    if isinstance(value, (int, float)):
        if np.isnan(value) or np.isinf(value):
            return None
        return float(value)
    
    # String ise
    value_str = str(value).strip()
    
    # Geçersiz değerler
    if value_str in ['-', '', 'NaN', 'nan', 'NA', 'null', 'None']:
        return None
    
    # Sayıya çevirmeyi dene
    try:
        # Virgülü noktaya çevir (Türkçe format)
        value_str = value_str.replace(',', '.')
        num = float(value_str)
        
        # Sonsuz veya NaN kontrolü
        if np.isnan(num) or np.isinf(num):
            return None
            
        return num
    except (ValueError, TypeError):
        return None


def clean_dataframe_numerics(df: pd.DataFrame, numeric_columns: list) -> pd.DataFrame:
    """
    DataFrame'deki tüm sayısal sütunları temizler
    """
    for col in numeric_columns:
        if col in df.columns:
            df[col] = df[col].apply(clean_numeric_value)
    
    return df


# ==============================
# DATABASE BAĞLANTISI
# ==============================

def get_db_connection():
    """SQLite veya PostgreSQL bağlantısı döner"""
    if USE_POSTGRESQL:
        try:
            import psycopg2
            conn = psycopg2.connect(
                host=PG_HOST,
                database=PG_DATABASE,
                user=PG_USER,
                password=PG_PASSWORD,
                port=PG_PORT
            )
            return conn
        except ImportError:
            print("ERROR: psycopg2 kurulu değil! pip install psycopg2-binary")
            exit(1)
    else:
        import os
        db_path = os.path.join(os.path.dirname(__file__) or ".", SQLITE_DB_PATH)
        conn = sqlite3.connect(
            db_path,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            check_same_thread=False,
        )
        return conn


def init_db(conn):
    """Tablo yoksa oluşturur"""
    cursor = conn.cursor()
    
    # measurements tablosu
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_local TIMESTAMP,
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
            ts_utc TIMESTAMP,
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
    """)
    conn.commit()


def get_last_real_data_state(conn) -> Tuple[Optional[str], Optional[str], Optional[datetime]]:
    """Son gerçek veri kaydını döner"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT file_name, date_folder, ts_utc
        FROM measurements
        WHERE datafile_status = 1 AND ts_utc IS NOT NULL
        ORDER BY ts_utc DESC
        LIMIT 1;
    """)
    row = cursor.fetchone()
    
    if not row:
        return None, None, None
    
    file_name, date_folder, ts_str = row
    
    # Timestamp parse
    if isinstance(ts_str, datetime):
        ts = ts_str
    elif isinstance(ts_str, str):
        try:
            ts = datetime.fromisoformat(ts_str.replace("T", " "))
        except:
            ts = None
    else:
        ts = None
    
    return file_name, date_folder, ts


# ==============================
# DOSYA İŞLEMLERİ
# ==============================

def filename_to_num(fname: str) -> int:
    """L8377545.CSV → 8377545"""
    m = re.search(r"L(\d+)\.CSV", fname, re.IGNORECASE)
    if not m:
        raise ValueError(f"Invalid filename: {fname}")
    return int(m.group(1))


def num_to_filename(num: int) -> str:
    """8377545 → L8377545.CSV"""
    return f"L{num:07d}.CSV"


def increment_folder_date(date_folder: str) -> str:
    """20251205 → 20251206"""
    dt = datetime.strptime(date_folder, "%Y%m%d")
    dt = dt + timedelta(days=1)
    return dt.strftime("%Y%m%d")


def download_file_with_retries(url: str, file_name: str) -> Optional[str]:
    """Dosyayı indirir, retry ile"""
    for attempt in range(1, RETRY_COUNT + 1):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            
            if resp.status_code == 200 and len(resp.content) > 0:
                # HTML hatası kontrolü
                if "<html" not in resp.text.lower()[:200]:
                    print(f"✓ {file_name} indirildi ({len(resp.content)} bytes)")
                    return resp.text
                else:
                    print(f"✗ {file_name} HTML döndü (404?)")
            else:
                print(f"✗ {file_name} status={resp.status_code}")
        
        except Exception as e:
            print(f"✗ {file_name} hata: {e}")
        
        if attempt < RETRY_COUNT:
            time.sleep(1)
    
    return None


def parse_csv_to_df(csv_text: str, file_name: str, file_url: str, date_folder: str) -> pd.DataFrame:
    """
    CSV'yi DataFrame'e parse eder
    ✅ Geçersiz değerleri güvenli handle eder
    """
    try:
        # CSV'yi oku - NOANSW dahil tüm geçersiz değerleri NA yap
        df_raw = pd.read_csv(
            StringIO(csv_text),
            sep=";",
            decimal=",",
            engine="python",
            na_values=['-', '', 'NaN', 'nan', 'NA', 'null', 'NOANSW', 'noansw'],  # ✅ NOANSW eklendi
            keep_default_na=True
        )
        
        # Sütun isimlerini temizle
        df_raw.columns = [str(c).strip() for c in df_raw.columns]
        
        # Timestamp parse - GÜN/AY/YIL formatı için
        ts_utc = None
        if "TIMESTAMP" in df_raw.columns:
            # 08/12/2025 18:15:00 formatını parse et
            ts_utc = pd.to_datetime(df_raw["TIMESTAMP"], format='%d/%m/%Y %H:%M:%S', errors="coerce")
            print(f"[CSV] Timestamp parse başarılı: {len(ts_utc.dropna())}/{len(ts_utc)} satır", flush=True)
        elif "Timestamp" in df_raw.columns:
            ts_utc = pd.to_datetime(df_raw["Timestamp"], format='%d/%m/%Y %H:%M:%S', errors="coerce")
        else:
            # İlk kolonu dene
            ts_utc = pd.to_datetime(df_raw.iloc[:, 0], errors="coerce", dayfirst=True)
        
        # Eğer timestamp parse edilemezse boş DataFrame döner
        if ts_utc is None or ts_utc.isna().all():
            print(f"⚠️  {file_name} - Timestamp parse edilemedi!", flush=True)
            return pd.DataFrame()
        
        ts_local = ts_utc + pd.to_timedelta(GMT_OFFSET_HOURS, unit="h")
        
        def get_col(name):
            """Sütun yoksa boş Series döner"""
            return df_raw[name] if name in df_raw.columns else pd.Series([pd.NA] * len(df_raw))
        
        # ✅ YENİ SÜTUN MAPLEME (yeni logger formatına göre)
        out = pd.DataFrame({
            "ts_local": ts_local.astype(str),
            "ts_utc": ts_utc.astype(str),
            
            # Ana meteorolojik veriler
            "temperature": get_col("tepe_sicaklik"),  # ✅ YENİ
            "rel_humidity": get_col("nem"),  # ✅ YENİ
            "abs_air_pressure": get_col("basinc"),  # ✅ YENİ
            "wind_speed": get_col("ruzgar_hizi"),  # ✅ YENİ
            "wind_direction": get_col("ruzgar_yonu"),  # ✅ YENİ
            "precip_intensity": get_col("yagis_miktari"),  # ✅ YENİ
            "precip_type_code": get_col("yagis_tipi"),  # ✅ YENİ
            "radiation": get_col("radyasyon"),  # ✅ YENİ
            
            # Kar verileri
            "snow_status": get_col("kar_durumu"),
            "snow_depth_mm": get_col("kar_yuk_mm"),
            "snow_depth_cm": get_col("kar_yuk_cm"),
            
            # Sensör sıcaklıkları
            "shm_block_temp": get_col("sensor_sicaklik"),
            "shm_ambient_temp": get_col("ortam_sicaklik"),
            
            # Güç verileri
            "voltage": get_col("voltaj"),  # ✅ YENİ
            "current": get_col("akim"),  # ✅ YENİ
            "power": get_col("guc"),  # ✅ YENİ
            "signal_status": get_col("sinyal_durum"),  # ✅ YENİ
            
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
            "depth_2_25m": get_col("2.25_metre"),  # ✅ Nokta var!
            "depth_2_00m": get_col("2_metre"),
            "depth_1_75m": get_col("1.75_metre"),  # ✅ Nokta var!
            "depth_1_50m": get_col("1_5_metre"),
            "depth_1_25m": get_col("1_25_metre"),
            "depth_1_00m": get_col("1_metre"),
            "depth_0_75m": get_col("0_75_metre"),
            "depth_0_50m": get_col("0.5_metre"),  # ✅ Nokta var!
            "depth_0_25m": get_col("0.25_metre"),  # ✅ Nokta var!
            "depth_0_00m": get_col("0_metre"),
            
            # Toprak sensörleri
            "soil_0_00m": get_col("0_metre_toprak_"),  # ✅ YENİ
            "soil_0_25cm": get_col("0_25_cm_toprak"),  # ✅ YENİ
            
            # Metadata
            "datafile_status": [1] * len(df_raw),
            "date_folder": date_folder,
            "file_name": file_name,
            "file_url": file_url,
            "line_index": range(len(df_raw)),
        })
        
        # ✅ TÜM SAYISAL SÜTUNLARI TEMİZLE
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
        
        out = clean_dataframe_numerics(out, numeric_columns)
        
        # Precip type mapping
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
        
        return out
        
    except Exception as e:
        print(f"⚠️  CSV parse hatası ({file_name}): {e}")
        # Boş DataFrame döner
        return pd.DataFrame()


def store_df(conn, df: pd.DataFrame):
    """DataFrame'i DB'ye yazar"""
    if df.empty:
        print("⚠️  Boş DataFrame, yazılmadı")
        return
    
    df.to_sql("measurements", conn, if_exists="append", index=False)


# ⭐ YENİ: Backend'e bildirim gönder
def notify_backend():
    """Backend'e yeni veri yazıldı sinyali gönder"""
    try:
        resp = requests.post(BACKEND_NOTIFY_URL, timeout=2)
        if resp.status_code == 200:
            print("📡 Backend'e güncelleme sinyali gönderildi")
        else:
            print(f"⚠️ Backend notify başarısız: {resp.status_code}")
    except Exception as e:
        # Sessizce devam et - backend kapalı olabilir
        pass


# ==============================
# BACKFILL (EKSİK VERİ DOLDURMA)
# ==============================

def backfill_missing_data(conn, start_ts: datetime, end_ts: datetime):
    """
    start_ts ile end_ts arasındaki eksik dosyaları doldurur
    """
    print(f"\n🔄 BACKFILL başlıyor: {start_ts} → {end_ts}")
    
    # Başlangıç dosyasını bul
    last_file_name, last_folder, last_ts_utc = get_last_real_data_state(conn)
    
    if not last_file_name:
        print("✗ Son dosya bulunamadı, backfill yapılamıyor")
        return
    
    base_num = filename_to_num(last_file_name)
    current_num = base_num + FILE_STEP
    current_folder = last_folder or INITIAL_FOLDER
    
    files_processed = 0
    consecutive_fails = 0
    
    now_logger = datetime.now() - timedelta(hours=GMT_OFFSET_HOURS)
    
    while consecutive_fails < MAX_CONSECUTIVE_UNREADABLE:
        file_name = num_to_filename(current_num)
        url = f"{BASE_LOG_URL}/{current_folder}/{file_name}"
        
        # Dosyayı çek
        csv_text = download_file_with_retries(url, file_name)
        
        # Yoksa bir sonraki güne bak
        if csv_text is None:
            next_folder = increment_folder_date(current_folder)
            alt_url = f"{BASE_LOG_URL}/{next_folder}/{file_name}"
            csv_text = download_file_with_retries(alt_url, file_name)
            
            if csv_text:
                current_folder = next_folder
                url = alt_url
            else:
                consecutive_fails += 1
                
                # ✅ GELECEK KONTROLÜ: 404 aldık, teorik zaman gelecekte mi?
                file_num_diff = current_num - base_num
                theoretical_time = last_ts_utc + timedelta(minutes=file_num_diff)
                
                if theoretical_time > now_logger:
                    print(f"⚠️ {file_name} henüz oluşturulmamış (teorik: {theoretical_time}, şimdi: {now_logger})")
                    print("🛑 Backfill durdu - geleceğe ulaştı!")
                    break
                
                current_num += FILE_STEP
                continue
        
        # Parse ve kaydet
        consecutive_fails = 0
        df = parse_csv_to_df(csv_text, file_name, url, current_folder)
        
        if df.empty:
            print(f"⚠️  {file_name} parse edilemedi, atlanıyor")
            current_num += FILE_STEP
            continue
        
        # Timestamp kontrolü (geleceğe gitmemek için)
        if "ts_utc" in df.columns:
            ts_series = pd.to_datetime(df["ts_utc"], errors="coerce").dropna()
            if len(ts_series) > 0:
                file_max = ts_series.max()
                if file_max > now_logger:
                    print(f"⚠️  {file_name} geleceğe ait, backfill durduruluyor")
                    break
        
        store_df(conn, df)
        conn.commit()
        
        files_processed += 1
        current_num += FILE_STEP
        
        if files_processed % 10 == 0:
            print(f"  📥 {files_processed} dosya işlendi...")
    
    print(f"✅ Backfill tamamlandı: {files_processed} dosya eklendi\n")
    
    # ⭐ Backfill bitince backend'e haber ver
    if files_processed > 0:
        notify_backend()


# ==============================
# STARTUP CHECK
# ==============================

def startup_check(conn):
    """
    Backend açılınca eksik verileri kontrol eder
    """
    print("\n" + "="*60)
    print("🔍 STARTUP CHECK")
    print("="*60)
    
    _, _, last_ts_utc = get_last_real_data_state(conn)
    
    if last_ts_utc is None:
        print("⚠️  Veritabanı boş, backfill gerekli")
        print("ℹ️  Lütfen önce init_db.py çalıştırın")
        return
    
    now_system = datetime.now()
    now_logger = now_system - timedelta(hours=GMT_OFFSET_HOURS)
    
    gap_minutes = (now_logger - last_ts_utc).total_seconds() / 60
    
    print(f"📊 Son kayıt: {last_ts_utc} (logger zamanı)")
    print(f"📊 Şu an: {now_logger} (logger zamanı)")
    print(f"📊 Fark: {gap_minutes:.1f} dakika")
    
    if gap_minutes > BACKFILL_GAP_THRESHOLD_MINUTES:
        print(f"\n⚠️  {gap_minutes/60:.1f} saatlik veri eksik!")
        print("🔄 Otomatik backfill başlatılıyor...")
        backfill_missing_data(conn, last_ts_utc, now_logger)
    else:
        print("✅ Veri güncel, normal çalışmaya başlanıyor")
    
    print("="*60 + "\n")


# ==============================
# NORMAL VERİ ÇEKME
# ==============================

def fetch_next_file(conn):
    """Bir sonraki dosyayı çeker ve DB'ye yazar"""
    _, _, last_ts_utc = get_last_real_data_state(conn)
    
    if last_ts_utc is None:
        print("✗ Son kayıt bulunamadı")
        return False
    
    last_file_name, last_folder, _ = get_last_real_data_state(conn)
    
    if not last_file_name:
        print("✗ Son dosya adı bulunamadı")
        return False
    
    base_num = filename_to_num(last_file_name)
    next_num = base_num + FILE_STEP
    current_folder = last_folder or INITIAL_FOLDER
    
    file_name = num_to_filename(next_num)
    url = f"{BASE_LOG_URL}/{current_folder}/{file_name}"
    
    # Dosyayı çek
    csv_text = download_file_with_retries(url, file_name)
    
    # Yoksa bir sonraki güne bak
    if csv_text is None:
        next_folder = increment_folder_date(current_folder)
        alt_url = f"{BASE_LOG_URL}/{next_folder}/{file_name}"
        csv_text = download_file_with_retries(alt_url, file_name)
        
        if csv_text:
            current_folder = next_folder
            url = alt_url
        else:
            print(f"✗ {file_name} bulunamadı (henüz oluşturulmamış olabilir)")
            return False
    
    # Parse ve kaydet
    df = parse_csv_to_df(csv_text, file_name, url, current_folder)
    
    if df.empty:
        print(f"⚠️  {file_name} parse edilemedi")
        return False
    
    # ✅ GELECEK KONTROLÜ - GELECEĞE GİTMEYİ ENGELLE
    now_logger = datetime.now() - timedelta(hours=GMT_OFFSET_HOURS)
    if "ts_utc" in df.columns:
        ts_series = pd.to_datetime(df["ts_utc"], errors="coerce").dropna()
        if len(ts_series) > 0 and ts_series.max() > now_logger:
            print(f"⚠️ {file_name} GELECEK VERİSİ ({ts_series.max()}), yazılmadı!")
            return False
    
    store_df(conn, df)
    conn.commit()
    
    print(f"✅ {file_name} eklendi ({len(df)} satır)")
    # ⭐ YENİ: Backend'e haber ver!
    notify_backend()
    
    return True


# ==============================
# MAIN LOOP
# ==============================

def main():
    print("\n" + "="*60)
    print("🚀 MeteoSens Veri Toplama Daemon")
    print("="*60)
    print(f"📍 Database: {'PostgreSQL' if USE_POSTGRESQL else 'SQLite'}")
    print(f"📍 Datalogger: {BASE_LOG_URL}")
    print(f"📍 Refresh: Her 5 dakikada bir")  # ✅ DEĞİŞTİ
    print(f"📡 Backend Notify: {BACKEND_NOTIFY_URL}")
    print("="*60)
    
    # DB bağlantısı
    conn = get_db_connection()
    init_db(conn)
    
    # İlk açılış kontrolü
    startup_check(conn)
    
    # Ana döngü
    last_scan_minute = -1
    
    print("\n🔄 Ana döngü başladı (Çıkmak için Ctrl+C)\n")
    
    try:
        while True:
            current_minute = datetime.now().minute
            
            # ✅ 5'in katı dakikalarda çalış
            if current_minute % 5 == 0 and current_minute != last_scan_minute:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                print(f"\n[{timestamp}] 📥 Veri çekiliyor...")
                
                fetch_next_file(conn)
                last_scan_minute = current_minute
            
            # 30 saniye bekle
            time.sleep(30)
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Daemon durduruluyor...")
        conn.close()
        print("✅ Bağlantı kapatıldı, çıkış yapılıyor\n")


if __name__ == "__main__":
    main()