# backend/pro_parser.py

from __future__ import annotations

from typing import Dict, Optional, List, Any
import pandas as pd


def parse_pro_file(pro_file_path: str) -> pd.DataFrame:
    """
    PRO dosyasından timestamp, HS ve Snowpack stability indekslerini çıkarır
    + EK: Her timestamp için kar tabakası (layer) bilgisini de parse eder.

    Returns:
        DataFrame with columns:
        - timestamp
        - hs_cm (kar yüksekliği)
        - Sk38, z_Sk38 (skier stability index ve derinliği)
        - Sn38, z_Sn38 (natural stability index ve derinliği)
        - Sdef, z_Sdef (deformation stability index ve derinliği)
        - stability_class (poor/fair/good)
        - layers (List[Dict]): her timestamp için katman listesi (ham -> sen hesaplayacaksın)
        - layer_series (Dict): ham 05xx layer serileri (height/density/temp/grain vs.)
    """

    def _to_float(x: str) -> Optional[float]:
        x = x.strip()
        if x == "" or x == "-999":
            return None
        try:
            return float(x)
        except ValueError:
            return None

    def _to_int(x: str) -> Optional[int]:
        x = x.strip()
        if x == "" or x == "-999":
            return None
        try:
            return int(float(x))
        except ValueError:
            return None

    # ✅ NiViz ile uyum (senin gözlemin: 3 -> poor gibi duruyor)
    # Ham değer sayı gelmezse (zaten poor/fair/good gelirse) olduğu gibi bırakacağız.
    class_mapping = {"1": "good", "2": "fair", "3": "poor"}

    records: List[Dict] = []
    current: Optional[Dict] = None
    debug_raw_classes_printed = 0

    # ----------------------------
    # LAYER PARSING (EK)
    # ----------------------------
    # PRO'da 05xx blokları aynı timestamp içinde gelir.
    # Biz: 0501/0502/0503/0512/0513/0534 vb. satırları ham seri olarak topluyoruz
    # ve flush sırasında "layers" listesine çeviriyoruz.
    def _reset_layer_series() -> Dict[str, Any]:
        return {
            # temel
            "height_cm": None,          # 0501 -> layer boundaries / heights
            "density_kg_m3": None,      # 0502
            "temperature_C": None,      # 0503
            # opsiyonel / varsa
            "grain_size_mm": None,      # 0512
            "grain_type": None,         # 0513 (string kodlar olabilir)
            "hardness": None,           # 0534 (numeric/HHI gibi)
        }

    def _ensure_list(v):
        return v if isinstance(v, list) else None

    def _parse_series_line(parts: List[str]) -> List[Any]:
        # PRO satırı: "code,n,<v1>,<v2>,...,<vn>"
        # bazı dosyalarda n düzgün değil/boş olabilir; biz 2. indeksten sonrası alıyoruz
        if len(parts) <= 2:
            return []
        return [p.strip() for p in parts[2:]]

    def _as_float_list(str_list: List[str]) -> List[Optional[float]]:
        out: List[Optional[float]] = []
        for s in str_list:
            out.append(_to_float(s))
        return out

    def _as_int_list(str_list: List[str]) -> List[Optional[int]]:
        out: List[Optional[int]] = []
        for s in str_list:
            out.append(_to_int(s))
        return out

    def _as_str_list(str_list: List[str]) -> List[Optional[str]]:
        out: List[Optional[str]] = []
        for s in str_list:
            s2 = s.strip()
            out.append(s2 if s2 != "" and s2 != "-999" else None)
        return out

    def _build_layers_from_series(series: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        height listesine göre katmanları üretir.
        - height_cm listesi boundaries gibi davranır: [z0, z1, z2, ...]
          => katman sayısı = len(height)-1
        Diğer seriler genelde layer sayısı kadar (len(height)-1) veya bazen len(height) olabilir.
        Biz güvenli bağlayacağız.
        """
        heights = series.get("height_cm")
        if not isinstance(heights, list) or len(heights) < 2:
            return []

        layers: List[Dict[str, Any]] = []
        n_layers = len(heights) - 1

        def pick(arr, i):
            if not isinstance(arr, list):
                return None
            # bazı seriler n_layers uzunluğunda (ideal)
            if 0 <= i < len(arr):
                return arr[i]
            return None

        for i in range(n_layers):
            z_bot = heights[i]
            z_top = heights[i + 1]
            thickness = None
            if isinstance(z_bot, (int, float)) and isinstance(z_top, (int, float)):
                thickness = z_top - z_bot

            layers.append(
                {
                    "i": i,
                    "z_bot_cm": z_bot,
                    "z_top_cm": z_top,
                    "thickness_cm": thickness,
                    # bağlı seriler (varsa)
                    "density_kg_m3": pick(series.get("density_kg_m3"), i),
                    "temperature_C": pick(series.get("temperature_C"), i),
                    "grain_size_mm": pick(series.get("grain_size_mm"), i),
                    "grain_type": pick(series.get("grain_type"), i),
                    "hardness": pick(series.get("hardness"), i),
                }
            )

        return layers

    def flush_current():
        nonlocal current
        if not current:
            return
        # timestamp yoksa yazma
        if current.get("timestamp") is None:
            current = None
            return

        # EK: katmanları oluştur (sadece ham parse; hesap yok)
        layer_series = current.get("layer_series") or _reset_layer_series()
        layers = _build_layers_from_series(layer_series)

        records.append(
            {
                "timestamp": current.get("timestamp"),
                "hs_cm": current.get("hs_cm"),
                "Sk38": current.get("Sk38"),
                "z_Sk38": current.get("z_Sk38"),
                "Sn38": current.get("Sn38"),
                "z_Sn38": current.get("z_Sn38"),
                "Sdef": current.get("Sdef"),
                "z_Sdef": current.get("z_Sdef"),
                "stability_class": current.get("stability_class"),
                # EK
                "layers": layers,
                "layer_series": layer_series,
            }
        )
        current = None

    try:
        with open(pro_file_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line:
                    continue

                # Timestamp satırı (0500,22.11.2019 00:00:00)
                if line.startswith("0500,"):
                    # Yeni timestamp başlıyor -> önce eski kaydı kapat
                    flush_current()

                    parts = line.split(",", 1)
                    ts_str = parts[1].strip() if len(parts) == 2 else None
                    current = {
                        "timestamp": ts_str,
                        "hs_cm": None,
                        "Sk38": None,
                        "z_Sk38": None,
                        "Sn38": None,
                        "z_Sn38": None,
                        "Sdef": None,
                        "z_Sdef": None,
                        "stability_class": None,
                        # EK
                        "layer_series": _reset_layer_series(),
                    }
                    continue

                # Eğer daha timestamp başlamadıysa devam
                if current is None:
                    continue

                # HS değerleri satırı (0501,1,898.94)
                # DİKKAT: 0501 hem HS gibi, hem layer boundary serisi gibi kullanılabiliyor.
                # Senin mevcut kodun HS için SON ELEMANI okuyordu.
                # Biz bunu AYNEN koruyoruz + ayrıca 0501 serisini layer height olarak da topluyoruz.
                if line.startswith("0501,"):
                    parts = line.split(",")
                    if len(parts) >= 3:
                        # (A) mevcut davranış: HS = son değer
                        hs = _to_float(parts[-1])
                        if hs is not None:
                            current["hs_cm"] = hs

                        # (B) EK: layer height serisi olarak da sakla
                        series_vals = _parse_series_line(parts)
                        # 0501 serisi çoğu dosyada boundary listesi (float)
                        heights = _as_float_list(series_vals)
                        # tamamı None ise boş say
                        if any(v is not None for v in heights):
                            current["layer_series"]["height_cm"] = heights
                    continue

                # Layer serileri (EK)
                # 0502 density, 0503 temperature, 0512 grain size, 0513 grain type, 0534 hardness
                if line.startswith("0502,"):
                    parts = line.split(",")
                    series_vals = _parse_series_line(parts)
                    dens = _as_float_list(series_vals)
                    if any(v is not None for v in dens):
                        current["layer_series"]["density_kg_m3"] = dens
                    continue

                if line.startswith("0503,"):
                    parts = line.split(",")
                    series_vals = _parse_series_line(parts)
                    temps = _as_float_list(series_vals)
                    if any(v is not None for v in temps):
                        current["layer_series"]["temperature_C"] = temps
                    continue

                if line.startswith("0512,"):
                    parts = line.split(",")
                    series_vals = _parse_series_line(parts)
                    gs = _as_float_list(series_vals)
                    if any(v is not None for v in gs):
                        current["layer_series"]["grain_size_mm"] = gs
                    continue

                if line.startswith("0513,"):
                    parts = line.split(",")
                    series_vals = _parse_series_line(parts)
                    gt = _as_str_list(series_vals)
                    if any(v is not None for v in gt):
                        current["layer_series"]["grain_type"] = gt
                    continue

                if line.startswith("0534,"):
                    parts = line.split(",")
                    series_vals = _parse_series_line(parts)
                    # hardness bazen HHI gibi string de gelebilir; float'a zorlamadan int/float dene
                    # burada en güvenlisi string saklamak ama sen hesap yapacağın için numeric işine yarayabilir
                    # önce float dene, olmazsa None
                    hv = _as_float_list(series_vals)
                    if any(v is not None for v in hv):
                        current["layer_series"]["hardness"] = hv
                    else:
                        # float çıkmadıysa string olarak sakla
                        hs_str = _as_str_list(series_vals)
                        if any(v is not None for v in hs_str):
                            current["layer_series"]["hardness"] = hs_str
                    continue

                # Stability indeksleri
                # Format: 0530,8,profile_type,stability_class,z_Sdef,Sdef,z_Sn38,Sn38,z_Sk38,Sk38
                if line.startswith("0530,"):
                    parts = line.split(",")
                    if len(parts) >= 10:
                        raw_class = parts[3].strip() if len(parts) > 3 else None

                        if debug_raw_classes_printed < 30:
                            print("DEBUG raw_class:", raw_class)
                            debug_raw_classes_printed += 1

                        mapped = class_mapping.get(raw_class, raw_class)
                        stability_class = (
                            str(mapped).strip().lower() if mapped is not None else None
                        )

                        current["z_Sdef"] = _to_float(parts[4]) if len(parts) > 4 else None
                        current["Sdef"] = _to_float(parts[5]) if len(parts) > 5 else None
                        current["z_Sn38"] = _to_float(parts[6]) if len(parts) > 6 else None
                        current["Sn38"] = _to_float(parts[7]) if len(parts) > 7 else None
                        current["z_Sk38"] = _to_float(parts[8]) if len(parts) > 8 else None
                        current["Sk38"] = _to_float(parts[9]) if len(parts) > 9 else None
                        current["stability_class"] = stability_class
                    continue

        # EOF -> son kaydı kapat
        flush_current()

        df = pd.DataFrame.from_records(
            records,
            columns=[
                "timestamp",
                "hs_cm",
                "Sk38",
                "z_Sk38",
                "Sn38",
                "z_Sn38",
                "Sdef",
                "z_Sdef",
                "stability_class",
                # EK
                "layers",
                "layer_series",
            ],
        )

        if df.empty:
            print("⚠️ PRO parsed but empty dataframe.")
            return df

        # Timestamp'i datetime'a çevir
        df["timestamp"] = pd.to_datetime(
            df["timestamp"], format="%d.%m.%Y %H:%M:%S", errors="coerce"
        )

        print("🟢 PRO ilk 5 timestamp:")
        print(df["timestamp"].head(5))
        print("🟢 PRO raw first 3:", df["timestamp"].head(3).tolist())
        print("🟢 PRO raw last 3:", df["timestamp"].tail(3).tolist())

        sk_min = pd.to_numeric(df["Sk38"], errors="coerce").min()
        sk_max = pd.to_numeric(df["Sk38"], errors="coerce").max()
        if pd.notna(sk_min) and pd.notna(sk_max):
            print(f"✅ PRO parsed: {len(df)} timestamps, Sk38 range: {sk_min:.3f}-{sk_max:.3f}")
        else:
            print(f"✅ PRO parsed: {len(df)} timestamps, Sk38 range: (no valid Sk38 values)")

        # küçük debug: layer var mı?
        try:
            n_with_layers = int(df["layers"].apply(lambda x: isinstance(x, list) and len(x) > 0).sum())
            print(f"🧱 Layer parsed timestamps: {n_with_layers}/{len(df)}")
        except Exception:
            pass

        return df

    except Exception as e:
        print(f"❌ Error parsing PRO file: {e}")
        import traceback

        traceback.print_exc()
        return pd.DataFrame()


def get_hs_summary(df: pd.DataFrame) -> dict:
    """
    HS verilerinin özetini döndür
    """
    if df is None or df.empty:
        return {}

    return {
        "total_timestamps": int(len(df)),
        "max_hs_cm": float(pd.to_numeric(df["hs_cm"], errors="coerce").max()),
        "min_hs_cm": float(pd.to_numeric(df["hs_cm"], errors="coerce").min()),
        "avg_hs_cm": float(pd.to_numeric(df["hs_cm"], errors="coerce").mean()),
        "start_date": df["timestamp"].min().isoformat() if pd.notna(df["timestamp"].min()) else None,
        "end_date": df["timestamp"].max().isoformat() if pd.notna(df["timestamp"].max()) else None,
    }
from typing import Dict, Any, List, Optional, Tuple

def detect_slab_structure(layers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Slab detection (tanımladığımız kurala göre)

    - Weak layer (varsayım): grain_type 4xx / 5xx / 6xx
    - Slab: weak layer'ın ÜSTÜNDE, ardışık şekilde, yeterince sert (P-K) katmanlar paketi
    - PRO hardness ölçeği (senin verinde): daha negatif = daha sert
        ör: -3 ~ 1F, -4/-5 ~ P-K, -6 ~ I
    - Slab present: slab_thickness >= 15 cm AND (slab gerçekten P-K sert)
    """

    def _grain_is_weak(gt: Any) -> bool:
        if gt is None:
            return False
        try:
            gt_int = int(float(gt))
            first_digit = gt_int // 100
            return first_digit in (4, 5, 6)
        except (ValueError, TypeError):
            return False

    def _parse_hardness(h: Any) -> Optional[float]:
        """Hardness numeric'e çevirmeye çalış."""
        if h is None:
            return None
        try:
            return float(h)
        except (ValueError, TypeError):
            return None

    def _detect_hardness_scale(layers_: List[Dict[str, Any]]) -> str:
        """
        Veride negatif hardness var mı?
        - varsa: 'neg' (daha negatif = daha sert)
        - yoksa: 'pos' (0..5 gibi pozitif ölçek olabilir)
        """
        vals = []
        for l in layers_:
            hv = _parse_hardness(l.get("hardness"))
            if hv is not None:
                vals.append(hv)
        if any(v < 0 for v in vals):
            return "neg"
        return "pos"

    def _is_slab_hard_enough(hv: Optional[float], scale: str) -> bool:
        """
        P–K slab eşiği:
        - neg ölçek: hv <= -4.0
        - pos ölçek (0=F,1=4F,2=1F,3=P,4=K,5=I varsayımı): hv >= 3.0
        """
        if hv is None:
            return False
        if scale == "neg":
            return hv <= -4.0
        else:
            return hv >= 3.0

    # --- boş / yok kontrolü ---
    if not layers:
        return {
            "slab_present": False,
            "weak_layer_idx": None,
            "weak_layer_depth_cm": None,
            "weak_layer_grain_type": None,
            "slab_thickness_cm": None,
            "slab_hardness_avg": None,
            "slab_layers_count": 0,
            "debug_weak_candidates": 0,
            "debug_hard_enough": False,
            "debug_thick_enough": False,
        }

    # 1) Weak layer adaylarını bul
    weak_candidates = [l for l in layers if _grain_is_weak(l.get("grain_type"))]

    if not weak_candidates:
        return {
            "slab_present": False,
            "weak_layer_idx": None,
            "weak_layer_depth_cm": None,
            "weak_layer_grain_type": None,
            "slab_thickness_cm": None,
            "slab_hardness_avg": None,
            "slab_layers_count": 0,
            "debug_weak_candidates": 0,
            "debug_hard_enough": False,
            "debug_thick_enough": False,
        }

    # En sığ weak layer (yüzeye en yakın): z_top en küçük
    weak_layer = min(weak_candidates, key=lambda x: (x.get("z_top_cm") if x.get("z_top_cm") is not None else 9999))
    weak_idx = weak_layer.get("i")
    weak_depth = weak_layer.get("z_top_cm") or weak_layer.get("z_bot_cm")
    weak_grain = weak_layer.get("grain_type")

    if weak_idx is None:
        # güvenlik
        return {
            "slab_present": False,
            "weak_layer_idx": None,
            "weak_layer_depth_cm": weak_depth,
            "weak_layer_grain_type": weak_grain,
            "slab_thickness_cm": None,
            "slab_hardness_avg": None,
            "slab_layers_count": 0,
            "debug_weak_candidates": len(weak_candidates),
            "debug_hard_enough": False,
            "debug_thick_enough": False,
        }

    # 2) Hardness ölçeğini tespit et (neg mi pos mu)
    scale = _detect_hardness_scale(layers)

    # 3) Slab paketini: weak layer üstünden başlayıp ARDIŞIK sert katmanları topla
    slab_layers: List[Dict[str, Any]] = []
    i = int(weak_idx) + 1

    while i < len(layers):
        l = layers[i]
        hv = _parse_hardness(l.get("hardness"))

        # Ardışıklık kuralı:
        # - hardness missing / yumuşaksa slab burada biter
        if not _is_slab_hard_enough(hv, scale):
            break

        slab_layers.append(l)
        i += 1

    # slab hiç yoksa
    if not slab_layers:
        return {
            "slab_present": False,
            "weak_layer_idx": int(weak_idx),
            "weak_layer_depth_cm": weak_depth,
            "weak_layer_grain_type": weak_grain,
            "slab_thickness_cm": 0.0,
            "slab_hardness_avg": None,
            "slab_layers_count": 0,
            "debug_weak_candidates": len(weak_candidates),
            "debug_hard_enough": False,
            "debug_thick_enough": False,
            "debug_scale": scale,
        }

    # 4) Slab kalınlığı
    slab_thickness = 0.0
    for sl in slab_layers:
        t = sl.get("thickness_cm")
        if isinstance(t, (int, float)):
            slab_thickness += float(t)

    thick_enough = slab_thickness >= 15.0

    # 5) Slab sertliği: (opsiyonel rapor) avg + ayrıca min (en kritik)
    hv_list = []
    for sl in slab_layers:
        hv = _parse_hardness(sl.get("hardness"))
        if hv is not None:
            hv_list.append(hv)

    avg_hardness = (sum(hv_list) / len(hv_list)) if hv_list else None
    min_hardness = min(hv_list) if hv_list else None
    max_hardness = max(hv_list) if hv_list else None

    # “hard_enough”: slab paketi zaten P-K filtresiyle toplandı.
    # ama ekstra güvenlik olsun diye tekrar teyit edelim:
    hard_enough = True
    if scale == "neg":
        # en az bir katman <= -4 olmalı; aslında hepsi öyle
        hard_enough = (min_hardness is not None and min_hardness <= -4.0)
    else:
        hard_enough = (max_hardness is not None and max_hardness >= 3.0)

    slab_present = hard_enough and thick_enough

    return {
        "slab_present": slab_present,
        "weak_layer_idx": int(weak_idx),
        "weak_layer_depth_cm": weak_depth,
        "weak_layer_grain_type": weak_grain,
        "slab_thickness_cm": round(slab_thickness, 2),
        "slab_hardness_avg": round(avg_hardness, 2) if avg_hardness is not None else None,
        "slab_layers_count": len(slab_layers),
        "debug_weak_candidates": len(weak_candidates),
        "debug_hard_enough": hard_enough,
        "debug_thick_enough": thick_enough,
        "debug_scale": scale,
        "debug_slab_hardness_min": min_hardness,
        "debug_slab_hardness_max": max_hardness,
    }


def add_slab_detection_to_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    PRO DataFrame'ine slab detection sonuçlarını ekler
    """
    if df.empty or 'layers' not in df.columns:
        print("⚠️ DataFrame boş veya 'layers' kolonu yok")
        return df
    
    slab_results = []
    for _, row in df.iterrows():
        layers = row.get('layers', [])
        result = detect_slab_structure(layers)
        slab_results.append(result)
    
    slab_df = pd.DataFrame(slab_results)
    df_out = pd.concat([df, slab_df], axis=1)
    
    print(f"✅ Slab detection tamamlandı: {int(df_out['slab_present'].sum())}/{len(df_out)} timestamp'te slab var")
    
    return df_out


from typing import Dict, Any, List, Optional, Tuple
import math

# -----------------------------
# Helpers
# -----------------------------
def _parse_hardness(h: Any) -> Optional[float]:
    if h is None:
        return None
    try:
        return float(h)
    except (ValueError, TypeError):
        return None

def _detect_hardness_scale(layers: List[Dict[str, Any]]) -> str:
    """neg hardness varsa 'neg', yoksa 'pos'."""
    vals = []
    for l in layers:
        hv = _parse_hardness(l.get("hardness"))
        if hv is not None:
            vals.append(hv)
    return "neg" if any(v < 0 for v in vals) else "pos"

def _is_weak_grain(gt: Any) -> bool:
    if gt is None:
        return False
    try:
        gt_int = int(float(gt))
        return (gt_int // 100) in (4, 5, 6)
    except (ValueError, TypeError):
        return False

def _is_slab_hard(hv: Optional[float], scale: str) -> bool:
    """
    P–K eşiği:
    - neg: hv <= -4
    - pos: hv >= 3
    """
    if hv is None:
        return False
    return (hv <= -4.0) if scale == "neg" else (hv >= 3.0)

def _safe_float(x: Any) -> Optional[float]:
    return x if isinstance(x, (int, float)) else None


# -----------------------------
# 1) Weak + slab paketini çıkar
# -----------------------------
def extract_weak_and_slab_package(layers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Output:
      {
        weak: {...} | None,
        slab: {...} | None,
        scale: "neg"|"pos"
      }
    """
    if not layers:
        return {"weak": None, "slab": None, "scale": "neg"}

    scale = _detect_hardness_scale(layers)

    weak_candidates = [l for l in layers if _is_weak_grain(l.get("grain_type"))]
    if not weak_candidates:
        return {"weak": None, "slab": None, "scale": scale}

    # en sığ weak layer: z_top en küçük (yüzeye yakın)
    weak = min(
        weak_candidates,
        key=lambda x: (x.get("z_top_cm") if x.get("z_top_cm") is not None else 999999),
    )
    weak_idx = weak.get("i")
    if weak_idx is None:
        return {"weak": None, "slab": None, "scale": scale}

    weak_seg = {
        "kind": "weak",
        "i": int(weak_idx),
        "z_bot_cm": weak.get("z_bot_cm"),
        "z_top_cm": weak.get("z_top_cm"),
        "thickness_cm": weak.get("thickness_cm"),
        "grain_type": weak.get("grain_type"),
        "grain_size_mm": weak.get("grain_size_mm"),
        "hardness": weak.get("hardness"),
        "density_kg_m3": weak.get("density_kg_m3"),
        "temperature_C": weak.get("temperature_C"),
    }

    # slab: weak üstünde ardışık P-K katmanlar
    slab_layers: List[Dict[str, Any]] = []
    i = int(weak_idx) + 1
    while i < len(layers):
        l = layers[i]
        hv = _parse_hardness(l.get("hardness"))
        if not _is_slab_hard(hv, scale):
            break
        slab_layers.append(l)
        i += 1

    if not slab_layers:
        return {"weak": weak_seg, "slab": None, "scale": scale}

    z_bot = slab_layers[0].get("z_bot_cm")
    z_top = slab_layers[-1].get("z_top_cm")

    thickness = 0.0
    hv_list: List[float] = []
    gt_list: List[Any] = []

    for sl in slab_layers:
        t = _safe_float(sl.get("thickness_cm"))
        if t is not None:
            thickness += t
        hv = _parse_hardness(sl.get("hardness"))
        if hv is not None:
            hv_list.append(hv)
        gt_list.append(sl.get("grain_type"))

    slab_seg = {
        "kind": "slab",
        "start_i": slab_layers[0].get("i"),
        "end_i": slab_layers[-1].get("i"),
        "z_bot_cm": z_bot,
        "z_top_cm": z_top,
        "thickness_cm": round(thickness, 2),
        "hardness_avg": round(sum(hv_list) / len(hv_list), 2) if hv_list else None,
        "hardness_min": min(hv_list) if hv_list else None,
        "hardness_max": max(hv_list) if hv_list else None,
        "grain_types": gt_list,  # istersen frontend'de özetlersin
        "layers_count": len(slab_layers),
    }

    return {"weak": weak_seg, "slab": slab_seg, "scale": scale}

def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))

def _hardness_strength01(h: Any, scale: str) -> float:
    """
    Sertlik -> 0..1
    neg: -1..-6 (daha negatif = daha sert)
    pos: 0..5 (daha büyük = daha sert)
    """
    try:
        hv = float(h)
    except (ValueError, TypeError):
        return 0.0

    if scale == "neg":
        # -1 -> 0, -6 -> 1
        hv = max(-6.0, min(-1.0, hv))
        return _clamp01(((-1.0) - hv) / 5.0)
    else:
        hv = max(0.0, min(5.0, hv))
        return _clamp01(hv / 5.0)


def compute_S_layer_structure(layers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Snowpack Layer Structure skorlaması (0..1)

    KURAL:
    - weak + slab YOK → S <= 0.30
    - weak VAR, slab YOK → ~0.25
    - weak + slab VAR → >=0.70 + thickness + hardness
    """

    pkg = extract_weak_and_slab_package(layers)
    weak = pkg.get("weak")
    slab = pkg.get("slab")
    scale = pkg.get("scale", "neg")

    has_weak = weak is not None
    has_slab = slab is not None
    has_problem = has_weak and has_slab

    slab_thick = 0.0
    slab_hard = None

    if slab:
        slab_thick = float(slab.get("thickness_cm") or 0.0)
        slab_hard = slab.get("hardness_avg")

    thick01 = _clamp01(slab_thick / 30.0)   # 30 cm → 1.0
    hard01 = _hardness_strength01(slab_hard, scale) if slab_hard is not None else 0.0

    if not has_problem:
        if not has_weak:
            S = 0.10
        else:
            S = 0.25
        S = min(0.30, S)
    else:
        S = 0.70 + 0.20 * thick01 + 0.10 * hard01
        S = _clamp01(S)

    return {
        "S_layer_structure": round(S, 4),
        "flag_weak": int(has_weak),
        "flag_slab": int(has_slab),
        "flag_problem": int(has_problem),
        "slab_thickness_cm": round(slab_thick, 2),
        "slab_hardness_avg": slab_hard,
    }
# -----------------------------
# 2) Çok layer'ı bin'lere indir (coarsen)
# -----------------------------
def coarsen_layers_to_bins(
    layers: List[Dict[str, Any]],
    bin_cm: float = 5.0,
    exclude_ranges: Optional[List[Tuple[float, float]]] = None,
) -> List[Dict[str, Any]]:
    """
    layers -> az sayıda "segment" üretir.

    exclude_ranges: [(z1,z2), ...] aralıklarını (örn weak/slab) bin'lemenin dışında tutmak için.
    """
    if not layers:
        return []

    exclude_ranges = exclude_ranges or []

    # layer'ları z ekseninde düzgün varsayıyoruz: z_bot < z_top
    # toplam aralık
    z_min = None
    z_max = None
    for l in layers:
        zb = _safe_float(l.get("z_bot_cm"))
        zt = _safe_float(l.get("z_top_cm"))
        if zb is None or zt is None:
            continue
        z_min = zb if z_min is None else min(z_min, zb)
        z_max = zt if z_max is None else max(z_max, zt)

    if z_min is None or z_max is None:
        return []

    def _in_excluded(zb: float, zt: float) -> bool:
        # bin tamamen excluded aralığa denk gelirse dışla
        for a, b in exclude_ranges:
            if a is None or b is None:
                continue
            # overlap varsa excluded say (daha güvenli)
            if not (zt <= a or zb >= b):
                return True
        return False

    # bins
    n_bins = int(math.ceil((z_max - z_min) / bin_cm))
    out: List[Dict[str, Any]] = []

    # layer lookup: her bin içinde hangi layer'lar var?
    # Basit yöntem: her bin için layers'ı dolaş (layers sayısı çoksa optimize ederiz)
    for bi in range(n_bins):
        b_bot = z_min + bi * bin_cm
        b_top = min(z_max, b_bot + bin_cm)

        if _in_excluded(b_bot, b_top):
            continue

        # bin'e katkı veren layer parçalarını topla (overlap ile ağırlıkla)
        total_w = 0.0
        dens_acc = 0.0
        temp_acc = 0.0
        hard_acc = 0.0
        hard_w = 0.0

        grain_votes: Dict[str, float] = {}

        for l in layers:
            zb = _safe_float(l.get("z_bot_cm"))
            zt = _safe_float(l.get("z_top_cm"))
            if zb is None or zt is None:
                continue

            overlap = min(b_top, zt) - max(b_bot, zb)
            if overlap <= 0:
                continue

            total_w += overlap

            dens = _safe_float(l.get("density_kg_m3"))
            if dens is not None:
                dens_acc += dens * overlap

            tmp = _safe_float(l.get("temperature_C"))
            if tmp is not None:
                temp_acc += tmp * overlap

            hv = _parse_hardness(l.get("hardness"))
            if hv is not None:
                hard_acc += hv * overlap
                hard_w += overlap

            gt = l.get("grain_type")
            if gt is not None:
                gts = str(gt)
                grain_votes[gts] = grain_votes.get(gts, 0.0) + overlap

        if total_w <= 0:
            continue

        # mode grain type (overlap ağırlıklı)
        grain_mode = None
        if grain_votes:
            grain_mode = max(grain_votes.items(), key=lambda kv: kv[1])[0]

        seg = {
            "kind": "background_bin",
            "z_bot_cm": round(b_bot, 2),
            "z_top_cm": round(b_top, 2),
            "thickness_cm": round(b_top - b_bot, 2),
            "density_kg_m3": round(dens_acc / total_w, 1) if total_w > 0 else None,
            "temperature_C": round(temp_acc / total_w, 2) if total_w > 0 else None,
            "hardness_avg": round(hard_acc / hard_w, 2) if hard_w > 0 else None,
            "grain_type_mode": grain_mode,
        }
        out.append(seg)

    return out


# -----------------------------
# 3) Frontend'e gidecek "viz payload"
# -----------------------------
def build_profile_viz_payload(
    layers: List[Dict[str, Any]],
    bin_cm: float = 5.0,
) -> Dict[str, Any]:
    """
    Çıktı:
      {
        scale: ...,
        segments: [ ... ]  # çizilecek rect'ler
      }

    segments sırası: z arttıkça (alttan üste) — frontend kolay çizsin diye.
    """
    pkg = extract_weak_and_slab_package(layers)
    weak = pkg["weak"]
    slab = pkg["slab"]
    scale = pkg["scale"]

    exclude = []
    if weak and _safe_float(weak.get("z_bot_cm")) is not None and _safe_float(weak.get("z_top_cm")) is not None:
        exclude.append((float(weak["z_bot_cm"]), float(weak["z_top_cm"])))
    if slab and _safe_float(slab.get("z_bot_cm")) is not None and _safe_float(slab.get("z_top_cm")) is not None:
        exclude.append((float(slab["z_bot_cm"]), float(slab["z_top_cm"])))

    background = coarsen_layers_to_bins(layers, bin_cm=bin_cm, exclude_ranges=exclude)

    segments: List[Dict[str, Any]] = []
    segments.extend(background)
    if weak:
        segments.append(weak)
    if slab:
        segments.append(slab)

    # alttan üste sırala (z_bot küçük -> büyük)
    def _z_key(s):
        zb = s.get("z_bot_cm")
        return zb if isinstance(zb, (int, float)) else 999999

    segments = sorted(segments, key=_z_key)

    return {
        "scale": scale,
        "bin_cm": bin_cm,
        "segments": segments,
        "has_weak": weak is not None,
        "has_slab": slab is not None,
        "weak": weak,
        "slab": slab,
    }


# -----------------------------
# 4) DataFrame'e eklemek istersen
# -----------------------------
def add_profile_viz_payload_to_df(df: pd.DataFrame, bin_cm: float = 5.0) -> pd.DataFrame:
    if df.empty or "layers" not in df.columns:
        return df

    payloads = []
    for _, row in df.iterrows():
        layers = row.get("layers", []) or []
        payloads.append(build_profile_viz_payload(layers, bin_cm=bin_cm))

    df_out = df.copy()
    df_out["profile_viz"] = payloads
    return df_out

# --- PACKING HELPERS (for plotting) ---

from typing import Any, Dict, List, Optional

# PRO grain code -> class label (legendindeki sınıflar)
def grain_label_from_pro_code(gt: Any) -> Optional[str]:
    if gt is None:
        return None
    try:
        code = int(float(gt))
    except (ValueError, TypeError):
        return None

    # En sık kullanılan SNOWPACK sınıfları (yaklaşık sınıflama)
    # 1xx: PP, 2xx: DF, 3xx: RG, 4xx: FC, 5xx: DH, 6xx: SH, 7xx: MF/Cr, 8xx: IF
    first = code // 100

    if first == 1:
        return "PP"
    if first == 2:
        return "DF"
    if first == 3:
        return "RG"
    if first == 4:
        return "FC"
    if first == 5:
        return "DH"
    if first == 6:
        return "SH"
    if first == 7:
        return "MF(cr)"
    if first == 8:
        return "IF"
    return None


def hardness_to_opacity(h: Any) -> float:
    """
    Opaklık fikri:
    - Negatif hardness ölçeğinde: daha negatif = daha sert -> daha opak
      ör: -6 çok opak, -3 daha şeffaf
    - Pozitif ölçek (0..5): daha büyük = daha sert -> daha opak
    """
    try:
        hv = float(h)
    except (ValueError, TypeError):
        return 0.35  # bilinmiyorsa orta-şeffaf

    # Negatif ölçek
    if hv < 0:
        # -1 .. -6 -> 0.45 .. 0.95 gibi
        hv_clamped = max(-6.0, min(-1.0, hv))
        # -1 => 0.45, -6 => 0.95
        return 0.45 + (abs(hv_clamped) - 1.0) * (0.50 / 5.0)

    # Pozitif ölçek (0..5)
    hv_clamped = max(0.0, min(5.0, hv))
    # 0 => 0.45, 5 => 0.95
    return 0.45 + hv_clamped * (0.50 / 5.0)


def pack_layers_for_plot(
    layers: List[Dict[str, Any]],
    target_cm: float = 3.0,
) -> List[Dict[str, Any]]:
    """
    Çok layer olduğunda çizim için "paket" üretir.

    Kural:
    - Yüzeyden alta doğru küçük katmanları biriktirir.
    - Paket kalınlığı ~ target_cm olunca yeni paket açar.
    - Paket içindeki "dominant grain label" (en kalın katkı yapan) seçilir.
    - density/temp/hardness paket içinde kalınlık ağırlıklı ortalama alınır.
    - opacity hardness'tan türetilir (sert = opak).
    """

    if not layers:
        return []

    packed: List[Dict[str, Any]] = []

    cur: Dict[str, Any] = {
        "z_bot_cm": None,
        "z_top_cm": None,
        "thickness_cm": 0.0,
        "grain_votes": {},  # label -> thickness contribution
        "density_wsum": 0.0,
        "temp_wsum": 0.0,
        "hard_wsum": 0.0,
        "w_sum": 0.0,
        "hard_w_sum": 0.0,
        "count": 0,
    }

    def _flush_current():
        if cur["thickness_cm"] <= 0:
            return

        # dominant grain
        label = None
        if cur["grain_votes"]:
            label = max(cur["grain_votes"].items(), key=lambda x: x[1])[0]

        density = None
        temp = None
        hard = None

        if cur["w_sum"] > 0:
            density = cur["density_wsum"] / cur["w_sum"] if cur["density_wsum"] != 0 else None
            temp = cur["temp_wsum"] / cur["w_sum"] if cur["temp_wsum"] != 0 else None

        if cur["hard_w_sum"] > 0:
            hard = cur["hard_wsum"] / cur["hard_w_sum"]

        packed.append(
            {
                "z_bot_cm": cur["z_bot_cm"],
                "z_top_cm": cur["z_top_cm"],
                "thickness_cm": round(cur["thickness_cm"], 2),
                "grain_label": label,
                "density_kg_m3": round(density, 1) if isinstance(density, (int, float)) else None,
                "temperature_C": round(temp, 2) if isinstance(temp, (int, float)) else None,
                "hardness": round(hard, 2) if isinstance(hard, (int, float)) else None,
                "opacity": round(hardness_to_opacity(hard), 2) if hard is not None else 0.35,
                "n_layers": cur["count"],
            }
        )

        # reset
        cur["z_bot_cm"] = None
        cur["z_top_cm"] = None
        cur["thickness_cm"] = 0.0
        cur["grain_votes"] = {}
        cur["density_wsum"] = 0.0
        cur["temp_wsum"] = 0.0
        cur["hard_wsum"] = 0.0
        cur["w_sum"] = 0.0
        cur["hard_w_sum"] = 0.0
        cur["count"] = 0

    for l in layers:
        t = l.get("thickness_cm")
        if not isinstance(t, (int, float)) or t <= 0:
            continue

        z_bot = l.get("z_bot_cm")
        z_top = l.get("z_top_cm")

        if cur["z_bot_cm"] is None:
            cur["z_bot_cm"] = z_bot
        cur["z_top_cm"] = z_top
        cur["thickness_cm"] += float(t)
        cur["count"] += 1

        # grain vote
        gl = grain_label_from_pro_code(l.get("grain_type"))
        if gl is not None:
            cur["grain_votes"][gl] = cur["grain_votes"].get(gl, 0.0) + float(t)

        # weighted averages
        dens = l.get("density_kg_m3")
        if isinstance(dens, (int, float)):
            cur["density_wsum"] += float(dens) * float(t)
            cur["w_sum"] += float(t)

        tmp = l.get("temperature_C")
        if isinstance(tmp, (int, float)):
            cur["temp_wsum"] += float(tmp) * float(t)
            if cur["w_sum"] == 0:
                cur["w_sum"] += float(t)

        h = l.get("hardness")
        try:
            hv = float(h) if h is not None else None
        except (ValueError, TypeError):
            hv = None
        if hv is not None:
            cur["hard_wsum"] += hv * float(t)
            cur["hard_w_sum"] += float(t)

        # paket tamam mı?
        if cur["thickness_cm"] >= target_cm:
            _flush_current()

    # kalan
    _flush_current()
    return packed

def add_layer_structure_S_to_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "layers" not in df.columns:
        return df

    rows = []
    for _, r in df.iterrows():
        layers = r.get("layers", []) or []
        rows.append(compute_S_layer_structure(layers))

    add = pd.DataFrame(rows, index=df.index)
    out = pd.concat([df, add], axis=1)
    return out
def add_structure_score_to_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    df['layers'] üzerinden S_layer_structure + flag'leri ekler.
    """
    if df is None or df.empty or "layers" not in df.columns:
        return df

    rows = []
    for _, r in df.iterrows():
        layers = r.get("layers", []) or []
        rows.append(compute_S_layer_structure(layers))

    out = df.copy()
    score_df = pd.DataFrame(rows, index=out.index)
    out = pd.concat([out, score_df], axis=1)
    return out

 
def add_packed_layers_to_df(df: pd.DataFrame, target_cm: float = 3.0) -> pd.DataFrame:
    """
    df'de her timestamp için packed_layers üretip kolona ekler.
    """
    if df is None or df.empty or "layers" not in df.columns:
        return df

    df = df.copy()
    df["packed_layers"] = df["layers"].apply(lambda ls: pack_layers_for_plot(ls, target_cm=target_cm))
    return df