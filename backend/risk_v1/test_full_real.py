from pathlib import Path
from datetime import datetime, timedelta
from danger_calculator import calculate_avalanche_danger


from slope_calculator import get_slope_and_aspect
import requests
import pandas as pd
import sys
sys.path.append(str(Path(__file__).parent.parent))


# Parse fonksiyonları
def parse_sections(text: str):
    sections = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]") and len(line) < 80:
            current = line.strip("[]")
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(raw.rstrip("\n"))
    return sections

def find_time_block(data_lines, target_dt: datetime):
    target_str = target_dt.strftime("%d.%m.%Y %H:%M:%S")
    i = 0
    while i < len(data_lines):
        if data_lines[i].startswith("0500,"):
            if target_str in data_lines[i]:
                j = i + 1
                while j < len(data_lines) and not data_lines[j].startswith("0500,"):
                    j += 1
                return data_lines[i:j]
        i += 1
    return None

def extract_0530(block_lines):
    for l in block_lines:
        if l.startswith("0530,"):
            parts = l.split(",")
            return {
                "Sk38": float(parts[9]),
                "z_Sk38": float(parts[8]),
                "Sn38": float(parts[7]),
                "stability_class": int(parts[3])
            }
    return None

def extract_heights_hardness(block_lines):
    heights = []
    hardness = []
    
    for l in block_lines:
        if l.startswith("0501,"):
            parts = l.split(",")
            n = int(parts[1])
            heights = [float(x) for x in parts[2:2+n]]
            break
    
    for l in block_lines:
        if l.startswith("0534,"):
            parts = l.split(",")
            n = int(parts[1])
            hardness = [float(x) for x in parts[2:2+n]]
            break
    
    return heights, hardness

def extract_hs_and_changes(block_lines):
    """0501'den HS çıkar"""
    for l in block_lines:
        if l.startswith("0501,"):
            parts = l.split(",")
            n = int(parts[1])
            heights = [float(x) for x in parts[2:2+n]]
            hs_cm = max(heights) if heights else 0
            return hs_cm
    return 0

def get_nasa_weather(lat: float, lon: float, date_str: str):
    """NASA POWER API'den gerçek hava durumu"""
    dt = datetime.strptime(date_str, "%d.%m.%Y")
    date_formatted = dt.strftime("%Y%m%d")
    prev_date = (dt - timedelta(days=1)).strftime("%Y%m%d")
    
    url = 'https://power.larc.nasa.gov/api/temporal/hourly/point'
    params = {
        'parameters': 'T2M,WS10M,WD10M,PRECTOTCORR',
        'community': 'RE',
        'longitude': lon,
        'latitude': lat,
        'start': prev_date,
        'end': date_formatted,
        'format': 'JSON'
    }
    
    response = requests.get(url, params=params, timeout=60)
    data = response.json()
    
    hour_key = dt.strftime("%Y%m%d%H")
    
    temp = float(data['properties']['parameter']['T2M'].get(hour_key, 0))
    wind_speed = float(data['properties']['parameter']['WS10M'].get(hour_key, 0))
    wind_dir = float(data['properties']['parameter']['WD10M'].get(hour_key, 0))
    precip = float(data['properties']['parameter']['PRECTOTCORR'].get(hour_key, 0))
    
    return {
        'temperature': temp,
        'wind_speed': wind_speed,
        'wind_direction': wind_dir,
        'precipitation': precip
    }

def get_max_slope_in_area(lat: float, lon: float, radius_km: float = 0.5):
    """Çevrede max eğim ara"""
    delta_deg = (radius_km / 111.0)
    grid_size = 5
    step = delta_deg * 2 / (grid_size - 1)
    
    slopes = []
    max_slope = 0
    max_lat = lat
    max_lon = lon
    center_slope = 0
    max_aspect = "Bilinmiyor"
    
    print(f"  🔍 {grid_size}x{grid_size} grid taraması yapılıyor...")
    
    for i in range(grid_size):
        for j in range(grid_size):
            test_lat = lat - delta_deg + (i * step)
            test_lon = lon - delta_deg + (j * step)
            
            try:
                result = get_slope_and_aspect(test_lat, test_lon)
                slope_val = result['slope']
                
                slopes.append({
                    'lat': test_lat,
                    'lon': test_lon,
                    'slope': slope_val,
                    'aspect_name': result['aspect_name']
                })
                
                if slope_val > max_slope:
                    max_slope = slope_val
                    max_lat = test_lat
                    max_lon = test_lon
                    max_aspect = result['aspect_name']
                
                if i == grid_size // 2 and j == grid_size // 2:
                    center_slope = slope_val
                    
            except Exception as e:
                continue
    
    if slopes:
        print(f"  ✅ Tarama tamamlandı: {len(slopes)} nokta")
        print(f"  📊 Eğim dağılımı: {min(s['slope'] for s in slopes):.1f}° - {max(s['slope'] for s in slopes):.1f}°")
    
    return {
        "max_slope": max_slope,
        "max_slope_lat": max_lat,
        "max_slope_lon": max_lon,
        "max_aspect": max_aspect,
        "center_slope": center_slope,
        "slope_points": slopes,
        "avg_slope": sum(s['slope'] for s in slopes) / len(slopes) if slopes else 0
    }

# ========== TAM GERÇEK TEST ==========

print("🔍 TAM GERÇEK VERİ İLE TEST")
print("="*60)

latitude = 38.128611
longitude = 42.8075

pro_path = Path(r"C:\Users\sevval\Desktop\TUBITAK\meteosens-project\backend\output2\external_sim_1768999705.pro")
text = pro_path.read_text(encoding="utf-8", errors="ignore")

sections = parse_sections(text)
data_lines = sections.get("DATA", [])

target_dt = datetime.strptime("12.01.2020 16:00:00", "%d.%m.%Y %H:%M:%S")
block = find_time_block(data_lines, target_dt)

if not block:
    print("❌ Block bulunamadı!")
    exit()

# 1) PRO'DAN VERİ
print("\n1️⃣ PRO Verileri çekiliyor...")
info0530 = extract_0530(block)
heights, hardness = extract_heights_hardness(block)
hs_cm = extract_hs_and_changes(block)

print(f"  ✅ Sk38: {info0530['Sk38']}")
print(f"  ✅ z_Sk38: {info0530['z_Sk38']} cm")
print(f"  ✅ Stability Class: {info0530['stability_class']}")
print(f"  ✅ HS: {hs_cm:.0f} cm")
print(f"  ✅ Katmanlar: {len(heights)}")

# 2) MAX EĞİM ÇEVREDE ARA!
print("\n2️⃣ Çevrede maksimum eğim aranıyor...")
area_result = get_max_slope_in_area(latitude, longitude, radius_km=0.5)

slope = area_result['max_slope']
aspect_name = area_result['max_aspect']
aspect_deg = 270  # Basitleştirilmiş

print(f"  ✅ Merkez Eğim: {area_result['center_slope']:.1f}°")
print(f"  ✅ Çevrede MAX Eğim: {slope:.1f}° ← BU KULLANILACAK!")
print(f"  ✅ Max Eğim Konum: ({area_result['max_slope_lat']:.4f}, {area_result['max_slope_lon']:.4f})")
print(f"  ✅ Ortalama Eğim: {area_result['avg_slope']:.1f}°")
print(f"  ✅ Yamaç: {aspect_name}")

# 3) NASA METEO
print("\n3️⃣ NASA POWER API'den hava durumu çekiliyor...")
weather = get_nasa_weather(latitude, longitude, "12.01.2020")

print(f"  ✅ Sıcaklık: {weather['temperature']:.2f}°C")
print(f"  ✅ Rüzgar: {weather['wind_speed']:.2f} m/s")
print(f"  ✅ Rüzgar Yönü: {weather['wind_direction']:.1f}°")
print(f"  ✅ Yağış: {weather['precipitation']:.2f} mm")

# 4) KAR DEĞİŞİMİ
hs_change_24h = 30
hs_change_72h = 80
print(f"\n  ⚠️  Kar değişimi (tahmini): {hs_change_24h} cm/24h")

# 5) HESAPLAMA
print("\n4️⃣ Risk hesaplanıyor...")

result = calculate_avalanche_danger(
    sk38=info0530['Sk38'],
    stability_class=info0530['stability_class'],
    z_sk38=info0530['z_Sk38'],
    heights=heights,
    hardness=hardness,
    hs_change_24h=hs_change_24h,
    hs_change_72h=hs_change_72h,
    temperature=weather['temperature'],
    wind_speed=weather['wind_speed'],
    wind_direction=weather['wind_direction'],
    precipitation=weather['precipitation'],
    slope=slope,  # ← MAX SLOPE!
    aspect=aspect_deg
)

print("\n" + "="*60)
print("🎯 ÇIĞ GÜNÜ - TAM GERÇEK VERİ SONUCU")
print("="*60)
print(f"\n💥 Danger Score: {result['danger_score']}/100")
print(f"⚠️  Danger Level: {result['danger_level']} ({result['level_name']})")

print(f"\n📊 Bileşenler:")
for key, val in result['components'].items():
    print(f"  {key}: {val}")

print(f"\n📝 {result['explanation']}")
print("="*60)