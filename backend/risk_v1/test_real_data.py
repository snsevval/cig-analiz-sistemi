from pathlib import Path
from datetime import datetime
from danger_calculator import calculate_avalanche_danger

# Parse fonksiyonları (dene_parse.py'den)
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
    
    # 0501 - Heights
    for l in block_lines:
        if l.startswith("0501,"):
            parts = l.split(",")
            n = int(parts[1])
            heights = [float(x) for x in parts[2:2+n]]
            break
    
    # 0534 - Hardness
    for l in block_lines:
        if l.startswith("0534,"):
            parts = l.split(",")
            n = int(parts[1])
            hardness = [float(x) for x in parts[2:2+n]]
            break
    
    return heights, hardness

# ========== GERÇEK TEST ==========

print("🔍 GERÇEK PRO VERİSİ İLE TEST")
print("="*60)

# PRO dosyasını oku
pro_path = Path(r"C:\Users\sevval\Desktop\TUBITAK\meteosens-project\backend\output2\external_sim_1768999705.pro")
text = pro_path.read_text(encoding="utf-8", errors="ignore")

sections = parse_sections(text)
data_lines = sections.get("DATA", [])

# 4 Şubat 2020, 12:00 - ÇIĞ GÜNÜ
target_dt = datetime.strptime("04.02.2020 12:00:00", "%d.%m.%Y %H:%M:%S")
block = find_time_block(data_lines, target_dt)

if not block:
    print("❌ Block bulunamadı!")
    exit()

# PRO verilerini çıkar
info0530 = extract_0530(block)
heights, hardness = extract_heights_hardness(block)

print(f"\n📊 PRO Verileri:")
print(f"  Sk38: {info0530['Sk38']}")
print(f"  z_Sk38: {info0530['z_Sk38']} cm")
print(f"  Stability Class: {info0530['stability_class']}")
print(f"  Katman sayısı: {len(heights)}")
print(f"  Hardness range: {min(hardness):.1f} to {max(hardness):.1f}")

# Meteoroloji (4 Şubat gerçek verileri - senin verdiğin)
temperature = 1.0  # °C
wind_speed = 1.0   # m/s (durgun hava!)
wind_direction = 300  # KB
precipitation = 6.0  # mm

# Kar değişimi (tahmini - PRO'dan çıkarılabilir)
hs_change_24h = 30  # cm
hs_change_72h = 80  # cm

# Topografya
slope = 35  # derece
aspect = 270  # Batı

print(f"\n🌤️ Meteoroloji:")
print(f"  Sıcaklık: {temperature}°C")
print(f"  Rüzgar: {wind_speed} m/s (DURGUN!)")
print(f"  Yağış: {precipitation} mm")
print(f"  24h kar: {hs_change_24h} cm")

print(f"\n🏔️ Topografya:")
print(f"  Eğim: {slope}°")
print(f"  Yamaç: {aspect}° (Batı)")

# TAM HESAPLAMA - GERÇEK HARDNESS İLE!
result = calculate_avalanche_danger(
    # PRO
    sk38=info0530['Sk38'],
    stability_class=info0530['stability_class'],
    z_sk38=info0530['z_Sk38'],
    heights=heights,
    hardness=hardness,  # ← GERÇEK HARDNESS!
    hs_change_24h=hs_change_24h,
    hs_change_72h=hs_change_72h,
    # Meteo
    temperature=temperature,
    wind_speed=wind_speed,
    wind_direction=wind_direction,
    precipitation=precipitation,
    # Topo
    slope=slope,
    aspect=aspect
)

print("\n" + "="*60)
print("🎯 ÇIĞ GÜNÜ SONUCU (GERÇEK HARDNESS İLE)")
print("="*60)
print(f"\n💥 Danger Score: {result['danger_score']}/100")
print(f"⚠️  Danger Level: {result['danger_level']} ({result['level_name']})")

print(f"\n📊 Bileşenler:")
print(f"  Stability:  {result['components']['stability']:.2f}/45")
print(f"  New Snow:   {result['components']['new_snow']:.2f}/25")
print(f"  Wind:       {result['components']['wind']:.2f}/20")
print(f"  Wet:        {result['components']['wet']:.2f}/10")
print(f"  ─────────────────────────")
print(f"  RAW TOTAL:  {result['components']['raw_total']:.2f}/100")
print(f"  Slope Mult: {result['components']['slope_multiplier']}x")

print(f"\n📝 Açıklama:")
print(f"  {result['explanation']}")

print("\n" + "="*60)
if result['danger_score'] >= 70:
    print("✅ BAŞARI! Gerçek çığı yüksek risk olarak tespit etti!")
elif result['danger_score'] >= 60:
    print("⚠️  İYİ! Yüksek risk tespit edildi, daha da iyileştirilebilir.")
else:
    print("❌ DÜŞÜK! Risk skoru yeterince yüksek değil.")
print("="*60)