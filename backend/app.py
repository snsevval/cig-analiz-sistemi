import re
import time
import sqlite3
from io import StringIO
from datetime import datetime, timedelta

import requests
import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

# ==============================
# AYARLAR 
# ==============================
BASE_LOG_URL = "http://178.242.126.254:8081/sdcard/LOG"
DB_PATH = "sensordb.sqlite"

# Veritabanı boşsa başlayacağı klasör ve dosya
INITIAL_FOLDER = "20251105"
INITIAL_FILE = "L8334030.CSV"

REQUEST_TIMEOUT = 5               # saniye
RETRY_COUNT = 1                   # her dosya için deneme sayısı
GMT_OFFSET_HOURS = 2              # logger saati sistemden 2 saat GERİ → gösterimde +2 saat
FILE_STEP = 10                    # Lxxxxxxx sayısındaki artış

MAX_CONSECUTIVE_UNREADABLE = 1440   # normal modda üst üste okunamayan dosya sınırı
MAX_FILES_PER_RUN = 1440          # normal modda her tarama çalıştırmasında işlenecek dosya sınırı

# Backfill modunda (ilk kurulum) kullanılacak çok büyük limit:
BACKFILL_MAX_CONSECUTIVE_UNREADABLE = 5000  # DB boşken, gerçek anlamda log sonuna geldiğimizden emin olmak için


# ==============================
# DURUM / YÜKLEME ÇUBUĞU + DEBUG
# ==============================

def set_status(msg: str):
    """Tek satırlık durum bilgisini güncelle."""
    placeholder = st.session_state.get("status_placeholder")
    if placeholder is not None:
        placeholder.write(msg)


def set_progress_from_ts(current_ts: datetime | None,
                         start_ts: datetime,
                         end_ts: datetime):
    """Tarih aralığına göre progress bar’ı güncelle."""
    pb = st.session_state.get("progress_bar")
    if pb is None:
        return

    if end_ts <= start_ts or current_ts is None:
        pb.progress(0.0)
        return

    frac = (current_ts - start_ts).total_seconds() / (end_ts - start_ts).total_seconds()
    frac = max(0.0, min(1.0, frac))
    pb.progress(frac)


def log_debug(msg: str):
    """
    Debug mesajını hem UI durum satırına hem de konsola yaz.
    (UI'de URL göstermiyoruz.)
    """
    set_status(msg)
    print(msg, flush=True)


def format_folder_date(date_folder: str) -> str:
    """'20251105' → '05/11/2025'"""
    if len(date_folder) != 8:
        return date_folder
    return f"{date_folder[6:8]}/{date_folder[4:6]}/{date_folder[0:4]}"


def increment_folder_date(date_folder: str) -> str:
    """'20251105' → '20251106'"""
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
    # Tablo yoksa oluştur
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
            "0_metre" REAL,
            "0_metre.1" REAL,
            "0_25_metre" REAL,
            "0.25_metre" REAL,
            "0.5_metre" REAL,
            "0_75_metre" REAL,
            "1_metre" REAL,
            "1_25_metre" REAL,
            "1_5_metre" REAL,
            "1.75_metre" REAL,
            "2_metre" REAL,
            "2.25_metre" REAL,
            "2_5_metre" REAL,
            "2_75_metre" REAL,
            "3_metre" REAL,
            "3_25_metre" REAL,
            "3_5_metre" REAL,
            "3_75_metre" REAL,
            "4_metre" REAL,
            "4_25_metre" REAL,
            "4_5metre" REAL,
            "4_75metre" REAL,
            "5metre" REAL,
            shm_block_temp REAL,
            shm_ambient_temp REAL,
            datafile_status INTEGER,
            ts_utc TEXT,
            date_folder TEXT,
            file_name TEXT,
            file_url TEXT,
            line_index INTEGER
        );
        """
    )
    conn.commit()

    # Eski DB'de eksik kolonlar varsa ekle
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(measurements);")
    cols = [row[1] for row in cur.fetchall()]

    needed_real_cols = [
        "temperature", "rel_humidity", "abs_air_pressure",
        "wind_speed", "wind_direction", "precip_intensity",
        "snow_depth_mm", "snow_depth_cm",
        "shm_block_temp", "shm_ambient_temp",
        "precip_type_code", "radiation"
    ]
    for c in needed_real_cols:
        if c not in cols:
            cur.execute(f'ALTER TABLE measurements ADD COLUMN "{c}" REAL;')

    text_cols = {
        "snow_status": "TEXT",
        "precip_type": "TEXT",
    }
    for c, t in text_cols.items():
        if c not in cols:
            cur.execute(f'ALTER TABLE measurements ADD COLUMN "{c}" {t};')

    height_cols = [
        "0_metre", "0_metre.1",
        "0_25_metre", "0.25_metre", "0.5_metre", "0_75_metre",
        "1_metre", "1_25_metre", "1_5_metre", "1.75_metre",
        "2_metre", "2_25_metre", "2_5_metre", "2_75_metre",
        "3_metre", "3_25_metre", "3_5_metre", "3_75_metre",
        "4_metre", "4_25_metre", "4_5metre", "4_75metre",
        "5metre",
    ]
    for c in height_cols:
        if c not in cols:
            cur.execute(f'ALTER TABLE measurements ADD COLUMN "{c}" REAL;')

    other_cols_types = {
        "ts_local": "TEXT",
        "ts_utc": "TEXT",
        "date_folder": "TEXT",
        "file_name": "TEXT",
        "file_url": "TEXT",
        "line_index": "INTEGER",
        "datafile_status": "INTEGER",
    }
    for c, t in other_cols_types.items():
        if c not in cols:
            cur.execute(f'ALTER TABLE measurements ADD COLUMN "{c}" {t};')

    conn.commit()


def get_last_state(conn):
    """
    Dönüş:
      - last_file_name: son işlenen dosya adı veya None
      - last_ts_any: DB'deki en büyük ts_utc (placeholder dahil) veya None
    """
    cur = conn.cursor()

    cur.execute("SELECT file_name FROM measurements ORDER BY id DESC LIMIT 1;")
    row = cur.fetchone()
    last_file_name = row[0] if row and row[0] is not None else None

    cur.execute("SELECT MAX(ts_utc) FROM measurements WHERE ts_utc IS NOT NULL;")
    row = cur.fetchone()
    last_ts_str = row[0] if row and row[0] is not None else None

    last_ts_any = None
    if last_ts_str:
        try:
            last_ts_any = datetime.fromisoformat(last_ts_str.replace("T", " "))
        except Exception:
            last_ts_any = None

    return last_file_name, last_ts_any


def get_last_folder(conn):
    """Son satırdan date_folder bilgisini al."""
    cur = conn.cursor()
    cur.execute("SELECT date_folder FROM measurements ORDER BY id DESC LIMIT 1;")
    row = cur.fetchone()
    return row[0] if row and row[0] is not None else None


def get_last_real_data_state(conn):
    """
    Son gerçek verili (datafile_status=1) satırı bulur (placeholder'ları atlar).

    Dönüş:
      - file_name_real
      - date_folder_real
      - last_real_ts_utc (datetime veya None)
    """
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


def get_first_ts_utc(conn):
    """Progress başlangıcı için ilk zaman damgasını al (logger zamanı)."""
    cur = conn.cursor()
    cur.execute("SELECT MIN(ts_utc) FROM measurements;")
    row = cur.fetchone()
    ts_str = row[0] if row and row[0] is not None else None
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("T", " "))
    except Exception:
        return None


def get_db_stats(conn):
    """Tüm veritabanı için toplam / boş / dolu oranı."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM measurements;")
    total = cur.fetchone()[0] or 0

    cur.execute("SELECT COUNT(*) FROM measurements WHERE datafile_status = 0;")
    empty = cur.fetchone()[0] or 0

    valid = total - empty
    ratio = (valid / total * 100.0) if total > 0 else 0.0
    return total, empty, valid, ratio


def get_db_row_count(conn) -> int:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM measurements;")
    return cur.fetchone()[0] or 0


# ==============================
# DOSYA İSİMLERİ
# ==============================

def filename_to_num(fname: str) -> int:
    """'L8334030.CSV' → 8334030"""
    m = re.search(r"L(\d+)\.CSV", fname, re.IGNORECASE)
    if not m:
        raise ValueError(f"Geçersiz dosya adı formatı: {fname}")
    return int(m.group(1))


def num_to_filename(num: int) -> str:
    """8334030 → 'L8334030.CSV' (7 haneli)"""
    return f"L{num:07d}.CSV"


# ==============================
# İNDİRME (RETRY İLE + DETAYLI LOG)
# ==============================

def download_file_with_retries(url: str, date_folder: str, file_name: str) -> str | None:
    """URL'den veri çek, RETRY_COUNT kadar dene. HTTP status ve içerik tipini logla."""
    date_str = format_folder_date(date_folder)

    for attempt in range(1, RETRY_COUNT + 1):
        if attempt == 1:
            log_debug(f"{date_str} tarihli {file_name} dosyası çekiliyor.")
        else:
            log_debug(f"{date_str} tarihli {file_name} dosyası {attempt}. deneme.")

        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)

            content_len = len(resp.content)
            print(
                f"[HTTP] {file_name} attempt={attempt} "
                f"status={resp.status_code} len={content_len} url={url}",
                flush=True,
            )

            head = resp.content[:200].decode(errors="ignore")
            if "<html" in head.lower():
                print(f"[HTTP] {file_name} HTML dönüyor, muhtemelen login/hata sayfası:", flush=True)
                print(head, flush=True)

            if resp.status_code == 200 and content_len > 0:
                log_debug(f"{date_str} tarihli {file_name} dosyası başarıyla çekildi (200)")
                return resp.text

        except Exception as e:
            print(f"DEBUG ERROR {file_name}: {e}", flush=True)

        time.sleep(1)

    log_debug(f"{date_str} tarihli {file_name} dosyası alınamadı (tüm denemeler başarısız)")
    return None


# ==============================
# CSV PARSE + DB'YE YAZMA
# ==============================

def parse_timestamp(df_raw: pd.DataFrame) -> pd.Series:
    """
    Olası formatlardan timestamp üret:
      - 'TIMESTAMP' kolonu (logger çıktısı)
      - 'Timestamp'
      - 'Date' + 'Time'
      - değilse ilk kolon fallback
    """
    cols = list(df_raw.columns)
    ts_utc = None

    if "TIMESTAMP" in cols:
        ts_col = df_raw["TIMESTAMP"].astype(str)
        ts_utc = pd.to_datetime(ts_col, errors="coerce", dayfirst=True)
        print(f"[TS] TIMESTAMP kolonundan parse denendi.", flush=True)

    elif "Timestamp" in cols:
        ts_col = df_raw["Timestamp"].astype(str)
        ts_utc = pd.to_datetime(ts_col, errors="coerce", dayfirst=True)
        print(f"[TS] Timestamp kolonundan parse denendi.", flush=True)

    elif {"Date", "Time"}.issubset(set(cols)):
        ts_str = df_raw["Date"].astype(str) + " " + df_raw["Time"].astype(str)
        ts_utc = pd.to_datetime(ts_str, errors="coerce", dayfirst=True)
        print(f"[TS] Date + Time kolonlarından parse denendi.", flush=True)

    else:
        first_col = cols[0]
        ts_utc = pd.to_datetime(df_raw[first_col], errors="coerce", dayfirst=True)
        print(f"[TS] İlk kolon '{first_col}' üzerinden datetime parse denendi.", flush=True)

    valid_count = ts_utc.notna().sum()
    print(f"[TS] Geçerli timestamp sayısı: {valid_count}/{len(df_raw)}", flush=True)

    return ts_utc


def map_precip_type(series: pd.Series) -> pd.Series:
    """Yağış tipi kodlarını metne map'ler."""
    def _map(v):
        import math
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return pd.NA
        try:
            code = int(float(v))
        except Exception:
            return "Bilinmiyor"
        if code == 0:
            return "Yok"
        elif code == 40:
            return "Bilinmiyor"
        elif code == 60:
            return "Yağmur"
        elif code == 70:
            return "Kar"
        else:
            return f"Bilinmeyen ({code})"

    return series.map(_map)


def parse_csv_to_df(csv_text: str,
                    date_folder: str,
                    file_name: str,
                    file_url: str,
                    datafile_status: int) -> pd.DataFrame:
    """
    CSV'yi DB şemasına uygun DataFrame'e çevirir.
    date_folder URL içinden zorla türetilir.
    """

    # URL'den klasör ismini çıkar → DB ile %100 tutarlı olsun
    m = re.search(r"/(\d{8})/", file_url)
    if m:
        real_folder = m.group(1)
    else:
        real_folder = date_folder

    df_raw = pd.read_csv(
        StringIO(csv_text),
        sep=";",
        decimal=",",
        engine="python"
    )
    df_raw.columns = [str(c).strip() for c in df_raw.columns]

    print(f"[CSV] {file_name} kolonları: {df_raw.columns.tolist()}", flush=True)

    # Timestamp (logger zamanı)
    ts_utc_raw = parse_timestamp(df_raw)
    ts_utc = ts_utc_raw.astype("datetime64[ns]")
    ts_local = ts_utc + pd.to_timedelta(GMT_OFFSET_HOURS, unit="h")  # logger +2 saat

    ts_utc_str = ts_utc.astype(str)
    ts_local_str = ts_local.astype(str)

    def get_col(name):
        if name in df_raw.columns:
            return df_raw[name]
        return pd.Series([pd.NA] * len(df_raw), index=df_raw.index)

    # Register bazlı okuma
    temperature = get_col("40001")
    rel_humidity = get_col("40003")
    abs_air_pressure = get_col("40005")
    wind_speed = get_col("40007")
    wind_direction = get_col("40009")
    precip_intensity = get_col("40011")

    precip_type_code = get_col("40013")
    radiation = get_col("40015")
    precip_type = map_precip_type(precip_type_code)

    snow_status = get_col("kar_durumu")
    snow_depth_mm = get_col("kar_yuk_mm")
    snow_depth_cm = get_col("kar_yuk_cm")
    shm_block_temp = get_col("sensor_sicaklik")
    shm_ambient_temp = get_col("ortam_sicaklik")

    # Yükseklik sensörleri
    c_0 = get_col("0_metre")
    c_0_2 = get_col("0_metre.1")
    c_0_25 = get_col("0_25_metre")
    c_0p25 = get_col("0.25_metre")
    c_0_5 = get_col("0.5_metre")
    c_0_75 = get_col("0_75_metre")
    c_1 = get_col("1_metre")
    c_1_25 = get_col("1_25_metre")
    c_1_5 = get_col("1_5_metre")
    c_1_75 = get_col("1.75_metre")
    c_2 = get_col("2_metre")
    c_2_25 = get_col("2.25_metre")
    c_2_5 = get_col("2_5_metre")
    c_2_75 = get_col("2_75_metre")
    c_3 = get_col("3_metre")
    c_3_25 = get_col("3_25_metre")
    c_3_5 = get_col("3_5_metre")
    c_3_75 = get_col("3_75_metre")
    c_4 = get_col("4_metre")
    c_4_25 = get_col("4_25_metre")
    c_4_5 = get_col("4_5metre")
    c_4_75 = get_col("4_75metre")
    c_5 = get_col("5metre")

    out = pd.DataFrame(
        {
            "ts_local": ts_local_str,
            "temperature": temperature,
            "rel_humidity": rel_humidity,
            "abs_air_pressure": abs_air_pressure,
            "wind_speed": wind_speed,
            "wind_direction": wind_direction,
            "precip_intensity": precip_intensity,
            "snow_status": snow_status,
            "snow_depth_mm": snow_depth_mm,
            "snow_depth_cm": snow_depth_cm,
            "precip_type_code": precip_type_code,
            "precip_type": precip_type,
            "radiation": radiation,

            "0_metre": c_0,
            "0_metre.1": c_0_2,
            "0_25_metre": c_0_25,
            "0.25_metre": c_0p25,
            "0.5_metre": c_0_5,
            "0_75_metre": c_0_75,
            "1_metre": c_1,
            "1_25_metre": c_1_25,
            "1_5_metre": c_1_5,
            "1.75_metre": c_1_75,
            "2_metre": c_2,
            "2.25_metre": c_2_25,
            "2_5_metre": c_2_5,
            "2_75_metre": c_2_75,
            "3_metre": c_3,
            "3_25_metre": c_3_25,
            "3_5_metre": c_3_5,
            "3_75_metre": c_3_75,
            "4_metre": c_4,
            "4_25_metre": c_4_25,
            "4_5metre": c_4_5,
            "4_75metre": c_4_75,
            "5metre": c_5,

            "shm_block_temp": shm_block_temp,
            "shm_ambient_temp": shm_ambient_temp,
            "datafile_status": [datafile_status] * len(df_raw),
            "ts_utc": ts_utc_str,
            "date_folder": real_folder,
            "file_name": file_name,
            "file_url": file_url,
            "line_index": range(len(df_raw)),
        },
        index=df_raw.index,
    )

    return out


def make_placeholder_df(ts_utc: datetime, file_url: str, file_name: str) -> pd.DataFrame:
    """
    Okunamayan / eksik dosyalar için tek satırlık placeholder DF üretir.
    Timestamp sürekliliği sağlanır, sensörler NaN, datafile_status=0.
    """
    ts_local = ts_utc + timedelta(hours=GMT_OFFSET_HOURS)

    m = re.search(r"/(\d{8})/", file_url)
    date_folder = m.group(1) if m else ""

    ts_utc_str = ts_utc.strftime("%Y-%m-%d %H:%M:%S")
    ts_local_str = ts_local.strftime("%Y-%m-%d %H:%M:%S")

    data = {
        "ts_local": [ts_local_str],
        "temperature": [pd.NA],
        "rel_humidity": [pd.NA],
        "abs_air_pressure": [pd.NA],
        "wind_speed": [pd.NA],
        "wind_direction": [pd.NA],
        "precip_intensity": [pd.NA],
        "snow_status": [pd.NA],
        "snow_depth_mm": [pd.NA],
        "snow_depth_cm": [pd.NA],
        "precip_type_code": [pd.NA],
        "precip_type": [pd.NA],
        "radiation": [pd.NA],

        "0_metre": [pd.NA],
        "0_metre.1": [pd.NA],
        "0_25_metre": [pd.NA],
        "0.25_metre": [pd.NA],
        "0.5_metre": [pd.NA],
        "0_75_metre": [pd.NA],
        "1_metre": [pd.NA],
        "1_25_metre": [pd.NA],
        "1_5_metre": [pd.NA],
        "1.75_metre": [pd.NA],
        "2_metre": [pd.NA],
        "2_25_metre": [pd.NA],
        "2_5_metre": [pd.NA],
        "2_75_metre": [pd.NA],
        "3_metre": [pd.NA],
        "3_25_metre": [pd.NA],
        "3_5_metre": [pd.NA],
        "3_75_metre": [pd.NA],
        "4_metre": [pd.NA],
        "4_25_metre": [pd.NA],
        "4_5metre": [pd.NA],
        "4_75metre": [pd.NA],
        "5metre": [pd.NA],

        "shm_block_temp": [pd.NA],
        "shm_ambient_temp": [pd.NA],
        "datafile_status": [0],
        "ts_utc": [ts_utc_str],
        "date_folder": [date_folder],
        "file_name": [file_name],
        "file_url": [file_url],
        "line_index": [0],
    }

    df = pd.DataFrame(data)
    return df


def store_df(conn, df: pd.DataFrame):
    df.to_sql("measurements", conn, if_exists="append", index=False)


# ==============================
# SUNUCUDAN VERİ ÇEKME DÖNGÜSÜ
# ==============================

def update_database_from_server(conn, backfill_mode: bool = False):
    """
    Dosya isimlerini art arda kontrol eder.

    - DB boşsa backfill_mode=True ile çağrılır:
        * MAX_CONSECUTIVE_UNREADABLE ve MAX_FILES_PER_RUN limitleri YOK SAYILIR
        * Placeholder kullanılmaz (sadece gerçek dosyalar yazılır)
    - Normal modda:
        * Placeholder mantığı aktif (10 dakikalık zaman adımını doldurmak için)
    """

    last_file_name, last_ts_any = get_last_state(conn)
    last_folder = get_last_folder(conn)
    real_file_name, real_folder, last_real_ts_utc = get_last_real_data_state(conn)

    log_debug(
        f"Başlangıç durumu: last_file_name={last_file_name}, "
        f"last_ts_any={last_ts_any}, real_file_name={real_file_name}, "
        f"last_real_ts_utc={last_real_ts_utc}, last_folder={last_folder}"
    )

    # Progress için başlangıç
    first_ts_utc = get_first_ts_utc(conn)
    if first_ts_utc is None:
        first_ts_utc = datetime.strptime(INITIAL_FOLDER, "%Y%m%d")

    # Şu anki gerçek zaman (system) ve buna göre logger zamanı
    now_system = datetime.now()
    now_logger = now_system - timedelta(hours=GMT_OFFSET_HOURS)
    end_ts_utc = now_logger

    if last_real_ts_utc is not None:
        current_for_progress = last_real_ts_utc
    elif last_ts_any is not None:
        current_for_progress = last_ts_any
    else:
        current_for_progress = first_ts_utc

    set_progress_from_ts(current_for_progress, first_ts_utc, end_ts_utc)

    # Başlangıç dosyası ve klasörü
    if real_file_name is not None:
        # Normal durum: DB'de en az bir gerçek veri var
        anchor_fname = real_file_name
        anchor_folder = real_folder or last_folder or INITIAL_FOLDER
        reason = "son gerçek veri kaydı"
    elif last_file_name is not None:
        # Hiç gerçek veri yok ama placeholder veya eski kayıtlar var
        anchor_fname = last_file_name
        anchor_folder = last_folder or INITIAL_FOLDER
        reason = "son satır (gerçek veri yok)"
    else:
        # DB tamamen boş
        anchor_fname = INITIAL_FILE
        anchor_folder = INITIAL_FOLDER
        reason = "ilk kurulum"

    base_num = filename_to_num(anchor_fname)
    next_num = base_num + FILE_STEP
    current_folder = anchor_folder

    log_debug(
        f"Tarama başlangıç noktası ({reason}, backfill_mode={backfill_mode}): "
        f"anchor_file={anchor_fname} (num={base_num}), "
        f"next_file={num_to_filename(next_num)}, "
        f"folder={current_folder}"
    )

    virtual_next_ts = last_real_ts_utc
    consecutive_unreadable = 0
    files_processed = 0

    while True:
        # Sadece NORMAL modda limitler geçerli
        if (not backfill_mode) and (consecutive_unreadable >= MAX_CONSECUTIVE_UNREADABLE):
            log_debug(
                f"Üst üste {MAX_CONSECUTIVE_UNREADABLE} dosya okunamadı. "
                "Muhtemelen mevcut dosyaların sonuna gelindi, durduruluyor."
            )
            break

        if (not backfill_mode) and (MAX_FILES_PER_RUN > 0) and (files_processed >= MAX_FILES_PER_RUN):
            log_debug(f"Bu çalıştırmada {MAX_FILES_PER_RUN} dosya işlendi, sonraki auto-refresh'te devam edilecek.")
            break

        file_name = num_to_filename(next_num)
        url = f"{BASE_LOG_URL}/{current_folder}/{file_name}"

        # Mevcut klasör
        csv_text = download_file_with_retries(url, current_folder, file_name)

        # Yoksa ertesi gün klasörü
        if csv_text is None:
            next_folder = increment_folder_date(current_folder)
            alt_url = f"{BASE_LOG_URL}/{next_folder}/{file_name}"
            csv_text_alt = download_file_with_retries(alt_url, next_folder, file_name)

            if csv_text_alt is not None:
                log_debug(
                    f"{file_name} dosyası {current_folder} yerine {next_folder} klasöründe bulundu, klasör güncellendi."
                )
                current_folder = next_folder
                url = alt_url
                csv_text = csv_text_alt
            else:
                # İki klasörde de yok → backfill modunda placeholder YOK
                consecutive_unreadable += 1

                # BACKFILL MODU: sadece sayacı büyüt ve devam et
                if backfill_mode:
                    if consecutive_unreadable >= BACKFILL_MAX_CONSECUTIVE_UNREADABLE:
                        log_debug(
                            f"Backfill modunda ardışık {BACKFILL_MAX_CONSECUTIVE_UNREADABLE} dosya bulunamadı. "
                            "Muhtemelen mevcut logların sonuna gelindi, backfill durduruluyor."
                        )
                        break

                    next_num += FILE_STEP
                    files_processed += 1
                    continue

                # NORMAL MOD: placeholder mantığı
                if last_real_ts_utc is None:
                    log_debug("Hiç gerçek veri yokken art arda dosya bulunamadı, placeholder yazılmadı.")
                    next_num += FILE_STEP
                    files_processed += 1
                    continue

                # Sıradaki teorik timestamp (logger zamanı), 10 dk adım
                if virtual_next_ts is None:
                    candidate_ts = last_real_ts_utc + timedelta(minutes=10)
                else:
                    candidate_ts = virtual_next_ts + timedelta(minutes=10)

                now_system = datetime.now()
                now_logger = now_system - timedelta(hours=GMT_OFFSET_HOURS)

                # Gelecek zamana placeholder YOK → artık şimdiki zamana kadar geldik, döngü bitir
                if candidate_ts > now_logger:
                    log_debug(
                        f"{file_name} için teorik timestamp {candidate_ts} "
                        f"şu anki logger zamanını ({now_logger}) geçti. "
                        "Gelecek zamana placeholder yazılmadı, döngü durduruldu."
                    )
                    break

                # Placeholder yaz
                virtual_next_ts = candidate_ts
                placeholder_df = make_placeholder_df(virtual_next_ts, url, file_name)
                store_df(conn, placeholder_df)
                conn.commit()

                set_progress_from_ts(virtual_next_ts, first_ts_utc, end_ts_utc)

                log_debug(
                    f"{file_name} için veri bulunamadı. "
                    f"Timestamp sürekliliği için placeholder eklendi: {virtual_next_ts}."
                )

                next_num += FILE_STEP
                files_processed += 1
                continue

        # Buraya geldiysek CSV var
        df = parse_csv_to_df(csv_text, current_folder, file_name, url, datafile_status=1)
        consecutive_unreadable = 0

        # Dosyanın timestamp analizi
        if "ts_utc" in df.columns:
            ts_series = pd.to_datetime(df["ts_utc"], errors="coerce")
            ts_series = ts_series.dropna().sort_values()

            if len(ts_series) > 0:
                file_min = ts_series.iloc[0]
                file_max = ts_series.iloc[-1]
                file_min_local = file_min + timedelta(hours=GMT_OFFSET_HOURS)
                file_max_local = file_max + timedelta(hours=GMT_OFFSET_HOURS)

                # GAP doldurma (SADECE NORMAL MODDA placeholder ile doldururuz)
                if (not backfill_mode) and (last_real_ts_utc is not None):
                    gap = file_min - last_real_ts_utc
                    ten_min = timedelta(minutes=10)
                    if gap > ten_min:
                        print(
                            f"[GAP] last_real_ts_utc={last_real_ts_utc}, "
                            f"file_min={file_min}, gap={gap} → placeholder doldurulacak.",
                            flush=True,
                        )
                        now_logger_gap = datetime.now() - timedelta(hours=GMT_OFFSET_HOURS)
                        expected_ts = last_real_ts_utc + ten_min
                        while expected_ts < file_min:
                            if expected_ts > now_logger_gap:
                                # Geleceğe taşmayalım
                                break
                            ph_df = make_placeholder_df(expected_ts, url, file_name)
                            store_df(conn, ph_df)
                            conn.commit()
                            virtual_next_ts = expected_ts
                            expected_ts += ten_min

                msg = (
                    f"{format_folder_date(current_folder)} tarihli {file_name} "
                    f"ilk ts (logger)={file_min}, son ts (logger)={file_max} "
                    f"| yerel ilk={file_min_local}, yerel son={file_max_local}"
                )
                log_debug(msg)
                print(f"[TS-FILE] {msg}", flush=True)

                candidate_max = file_max
                if (last_real_ts_utc is None) or (candidate_max > last_real_ts_utc):
                    last_real_ts_utc = candidate_max
                    virtual_next_ts = last_real_ts_utc
                    print(f"[TS] last_real_ts_utc güncellendi: {last_real_ts_utc}", flush=True)
            else:
                print(f"[TS] {file_name} içinde geçerli ts_utc bulunamadı.", flush=True)

        # Dosyanın kendisini yaz
        if df is not None:
            store_df(conn, df)
            conn.commit()

        ref_ts = last_real_ts_utc if last_real_ts_utc is not None else first_ts_utc
        set_progress_from_ts(ref_ts, first_ts_utc, end_ts_utc)

        next_num += FILE_STEP
        files_processed += 1

    log_debug(f"Veri tarama döngüsü sona erdi (backfill_mode={backfill_mode}, işlenen dosya sayısı={files_processed}).")


# ==============================
# DASHBOARD YARDIMCI FONKSİYONLAR
# ==============================

def get_data_for_range(conn, start_date, end_date):
    """Seçilen tarih aralığındaki (yerel zaman) verileri getir."""
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time())

    query = """
        SELECT *
        FROM measurements
        WHERE ts_local IS NOT NULL
          AND ts_local >= ?
          AND ts_local <= ?
        ORDER BY ts_local DESC;
    """
    df = pd.read_sql_query(
        query,
        conn,
        params=(
            start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        )
    )
    return df


# ==============================
# SCAN ZAMANLAMA
# ==============================

def should_run_scan() -> bool:
    """
    Arka plan taraması yalnızca dakikanın 10'un katı olduğu anlarda (00,10,20,...) çalışsın.
    Aynı dakika içinde birden çok kez tetiklenmesin.
    """
    now = datetime.now()
    minute = now.minute

    # Dakikanın 10'un katı olması şartı
    if minute % 10 != 0:
        return False

    # Aynı dakika içinde birden fazla kez tetiklenmeyi engelle
    key = ("scan_minute", now.year, now.month, now.day, now.hour, minute)
    last_key = st.session_state.get("last_scan_minute_key")

    if last_key == key:
        return False

    # Bu dakika için tarama yapılacağını kaydet
    st.session_state["last_scan_minute_key"] = key
    return True


# ==============================
# KULLANICI ARAYÜZ
# ==============================

def main():
    st.set_page_config(
        page_title="Meteoroloji İzleme Sistemi",
        page_icon="📈",
        layout="wide",
    )

    # 1 dakikada bir auto-refresh
    st_autorefresh(interval=60 * 1000, key="auto_refresh")

    # Deploy / toolbar vs gizle
    st.markdown(
        """
        <style>
        [data-testid="stToolbar"] {visibility: hidden;}
        [data-testid="stDecoration"] {display: none;}
        [data-testid="stStatusWidget"] {display: none;}
        [data-testid="stDeployButton"] {display: none;}
        button[data-testid="baseButton-secondary"][aria-label="Manage app"] {display:none;}
        </style>
        """,
        unsafe_allow_html=True,
    )

    import os

    # Logo + başlık
    try:
        script_dir = os.path.dirname(__file__) if '__file__' in globals() else '.'
        logo_path = os.path.join(script_dir, 'logo2licizgili.png')

        _, center_col, _ = st.columns([1, 2, 1])
        with center_col:
            if os.path.exists(logo_path):
                try:
                    import base64
                    with open(logo_path, 'rb') as _f:
                        _data = _f.read()
                    _b64 = base64.b64encode(_data).decode('utf-8')
                    img_html = f"<img src='data:image/png;base64,{_b64}' width='360' style='display:block;margin-left:auto;margin-right:auto;'/>"
                    center_col.markdown(img_html, unsafe_allow_html=True)
                except Exception:
                    center_col.image(logo_path, use_container_width=False, width=360)

            center_col.markdown("<div style='text-align:center; color:gray; margin-bottom:12px;'>2025</div>", unsafe_allow_html=True)
    except Exception:
        pass

    st.markdown("<h1 style='text-align:center; margin:6px 0;'>Meteoroloji İzleme Sistemi</h1>", unsafe_allow_html=True)

    # ÜST SAĞ KÖŞEDE "Grafikleri göster" BUTONU
    top_left, top_right = st.columns([6, 1])
    with top_right:
        st.markdown(
            """
            <div style="text-align:right; margin-top:4px; margin-bottom:8px;">
                <a href="http://localhost:5000" target="_blank">
                    <button style="
                        background-color:#1f77b4;
                        color:white;
                        padding:6px 12px;
                        border:none;
                        border-radius:4px;
                        cursor:pointer;
                        font-size:14px;
                    ">
                        Grafikleri göster
                    </button>
                </a>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Durum satırı + progress bar
    if "status_placeholder" not in st.session_state:
        st.session_state["status_placeholder"] = st.empty()
    if "progress_bar" not in st.session_state:
        st.session_state["progress_bar"] = st.progress(0.0)

    # DB setup
    conn = get_db_connection()
    init_db(conn)

    # =========================
    # 1) İLK AÇILIŞ ÖZEL DURUMU
    # =========================
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM measurements;")
    total_rows = cur.fetchone()[0] or 0

    force_initial_scan = (total_rows == 0)

    if force_initial_scan:
        log_debug("İlk açılış: veritabanı boş, backfill_mode=True ile tarama hemen başlatılıyor...")

        try:
            # İlk kurulumu LIMITSİZ yap: backfill_mode=True (placeholder yok)
            update_database_from_server(conn, backfill_mode=True)
            log_debug("İlk tam tarama (backfill) tamamlandı.")
        except Exception as e:
            log_debug(f"İlk tarama sırasında hata: {e}")

    else:
        # =========================
        # 2) NORMAL 10 DAKİKA KURALI
        # =========================
        if should_run_scan():
            log_debug("Arka plan taraması (normal mod, senkron) başlıyor...")

            try:
                update_database_from_server(conn, backfill_mode=False)
                log_debug("Arka plan taraması (normal mod) tamamlandı.")
            except Exception as e:
                log_debug(f"Veri taraması sırasında hata: {e}")
        else:
            log_debug("Yeni verileri çekmek için 10 dakikanın dolması bekleniyor...")

    # === SON 1 SAATTE YENİ VERİ GELMİŞ Mİ KONTROLÜ ===
    try:
        _, _, last_real_ts_utc = get_last_real_data_state(conn)

        if last_real_ts_utc is not None:
            now_system = datetime.now()
            # logger saati sistemden GMT_OFFSET_HOURS kadar geri
            now_logger = now_system - timedelta(hours=GMT_OFFSET_HOURS)

            # Son gerçek kaydın timestamp'i, logger zamanına göre 1 saatten eskiyse uyar
            if last_real_ts_utc < now_logger - timedelta(hours=1):
                last_local = last_real_ts_utc + timedelta(hours=GMT_OFFSET_HOURS)

                warn_msg = (
                    "⚠️ Son 1 saattir dataloggerdan yeni veri alınamıyor. "
                    f"Son kayıt (logger saati): {last_real_ts_utc.strftime('%Y-%m-%d %H:%M:%S')}, "
                    f"yerel saat: {last_local.strftime('%Y-%m-%d %H:%M:%S')}"
                )
                set_status(warn_msg)
    except Exception as e:
        print(f"[WARN] Son 1 saatlik veri kontrolünde hata: {e}", flush=True)

    # Varsayılan tarih aralığı (son 7 gün, yerel)
    now_system = datetime.now()
    today_local = now_system.date()
    default_end = today_local
    default_start = default_end - timedelta(days=7)

    # ÜST MENÜ FİLTRELERİ
    st.markdown("### Tarih Aralığı")
    col_f1, col_f2, col_f3 = st.columns([2, 2, 1])

    with col_f1:
        start_date = st.date_input("Başlangıç tarihi", value=default_start)
    with col_f2:
        end_date = st.date_input("Bitiş tarihi", value=default_end)

    # Tarih sırasını garanti et
    if start_date > end_date:
        start_date, end_date = end_date, start_date

    with col_f3:
        show_placeholders = st.checkbox("Boşlukları göster / gizle", value=False)

    # Seçili gün sayısı
    day_count = (end_date - start_date).days + 1

    # Seçili aralıktaki ham veri (placeholder dahil)
    df_range_raw = get_data_for_range(conn, start_date, end_date)

    # Aralıktaki toplam / boş / dolu
    if not df_range_raw.empty and "datafile_status" in df_range_raw.columns:
        range_total = len(df_range_raw)
        range_empty = int((df_range_raw["datafile_status"] == 0).sum())
        range_valid = range_total - range_empty
        range_ratio = (range_valid / range_total * 100.0) if range_total > 0 else 0.0
    else:
        range_total = len(df_range_raw)
        range_empty = 0
        range_valid = range_total
        range_ratio = 100.0 if range_total > 0 else 0.0

    # Tüm DB için istatistikler
    db_total, db_empty, db_valid, db_ratio = get_db_stats(conn)

    # Seçili aralıkta gösterilecek DF (placeholder filtreli / filtresiz)
    if not show_placeholders and "datafile_status" in df_range_raw.columns:
        df_display_src = df_range_raw[df_range_raw["datafile_status"] == 1].copy()
    else:
        df_display_src = df_range_raw.copy()

    # ÜSTTE BİLGİ KARTLARI
    st.markdown("### Veri Özeti")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Seçili aralık toplam satır", f"{range_total}")
    with c2:
        st.metric("Seçili aralık boş veri satırı", f"{range_empty}")
    with c3:
        st.metric("Seçili aralık geçerli veri oranı", f"{range_ratio:.1f} %")
    with c4:
        st.metric("Seçili aralık gün sayısı", f"{day_count} gün")

    c5, c6, c7, _ = st.columns(4)
    with c5:
        st.metric("DB toplam satır", f"{db_total}")
    with c6:
        st.metric("DB boş veri satırı", f"{db_empty}")
    with c7:
        st.metric("DB geçerli veri oranı", f"{db_ratio:.1f} %")

    # Seçili aralıkta gösterilecek DF
    st.subheader("Veri Tablosu")

    if df_display_src.empty:
        st.info("Seçilen tarih aralığında gösterilecek veri bulunamadı.")
    else:
        col_label_map = {
            "ts_local": "Zaman (Yerel)",
            "temperature": "Sıcaklık (°C)",
            "rel_humidity": "Bağıl Nem (%)",
            "abs_air_pressure": "Mutlak Hava Basıncı (hPa)",
            "wind_speed": "Rüzgar Hızı (m/s)",
            "wind_direction": "Rüzgar Yönü (°)",
            "precip_intensity": "Yağış Şiddeti (l/m²/h)",
            "precip_type_code": "Yağış Tipi Kodu",
            "precip_type": "Yağış Tipi",
            "radiation": "Işınım",
            "snow_status": "Kar Durumu",
            "snow_depth_mm": "Kar Yüksekliği (mm)",
            "snow_depth_cm": "Kar Yüksekliği (cm)",
            "0_metre": "0 m",
            "0_metre.1": "0 m (2)",
            "0_25_metre": "0.25 m",
            "0.25_metre": "0.25 m (2)",
            "0.5_metre": "0.5 m",
            "0_75_metre": "0.75 m",
            "1_metre": "1 m",
            "1_25_metre": "1.25 m",
            "1_5_metre": "1.5 m",
            "1.75_metre": "1.75 m",
            "2_metre": "2 m",
            "2_25_metre": "2.25 m",
            "2_5_metre": "2.5 m",
            "2_75_metre": "2.75 m",
            "3_metre": "3 m",
            "3_25_metre": "3.25 m",
            "3_5_metre": "3.5 m",
            "3_75_metre": "3.75 m",
            "4_metre": "4 m",
            "4_25_metre": "4.25 m",
            "4_5metre": "4.5 m",
            "4_75metre": "4.75 m",
            "5metre": "5 m",
            "shm_block_temp": "SHM Blok Sıcaklığı (°C)",
            "shm_ambient_temp": "SHM Ortam Sıcaklığı (°C)",
            "datafile_status": "Veri Durumu (1=Gerçek,0=Boş)",
            "ts_utc": "Zaman (Logger)",
            "date_folder": "Klasör",
            "file_name": "Dosya",
            "file_url": "Kaynak URL",
            "line_index": "Satır",
        }

        df_display = df_display_src.rename(columns=col_label_map)

        # Tablo üst sağ köşesine yakın CSV indirme butonu
        tcol1, tcol2 = st.columns([5, 1])
        with tcol2:
            csv_data = df_display.to_csv(index=False).encode("utf-8")
            file_name = f"meteo_veri_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
            st.download_button(
                label="Verileri CSV indir",
                data=csv_data,
                file_name=file_name,
                mime="text/csv",
            )

        st.dataframe(df_display, use_container_width=True)

    conn.close()


if __name__ == "__main__":
    main()
