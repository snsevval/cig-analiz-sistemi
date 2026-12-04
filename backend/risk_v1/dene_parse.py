from pathlib import Path
from datetime import datetime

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
                "profile_type": parts[2],
                "stability_class_raw": parts[3],
                "z_Sdef": float(parts[4]),
                "Sdef": float(parts[5]),
                "z_Sn38": float(parts[6]),
                "Sn38": float(parts[7]),
                "z_Sk38": float(parts[8]),
                "Sk38": float(parts[9]),
            }
    return None

# ========== TEST BAŞLAT ==========
pro_path = Path(r"C:\Users\sevval\Desktop\TUBITAK\meteosens-project\backend\output2\external_sim_1768999705.pro")
text = pro_path.read_text(encoding="utf-8", errors="ignore")

sections = parse_sections(text)
data_lines = sections.get("DATA", [])

# ÇIĞ GÜNÜ: 4 Şubat 2020, 12:00
target_dt = datetime.strptime("04.02.2020 12:00:00", "%d.%m.%Y %H:%M:%S")
block = find_time_block(data_lines, target_dt)

if block:
    info0530 = extract_0530(block)
    if info0530:
        print("\n✅ 0530 PARSED:")
        print(f"  Sk38 (stability): {info0530['Sk38']}")
        print(f"  z_Sk38 (depth): {info0530['z_Sk38']} cm")
        print(f"  Sn38: {info0530['Sn38']}")
        print(f"  z_Sn38: {info0530['z_Sn38']} cm")
        print(f"  Sdef: {info0530['Sdef']}")
        print(f"  stability_class: {info0530['stability_class_raw']}")
    else:
        print("❌ 0530 line not found in block!")
else:
    print("❌ Block not found!")

    # ... (önceki kodlar)

if block:
    # 0530 zaten aldık
    
    # ========== 0501 HEIGHTS ==========
    line_0501 = None
    for l in block:
        if l.startswith("0501,"):
            line_0501 = l
            break
    
    if line_0501:
        parts = line_0501.split(",")
        n = int(parts[1])
        heights = [float(x) for x in parts[2:2+n]]
        print(f"\n✅ 0501 HEIGHTS:")
        print(f"  Katman sayısı: {n}")
        print(f"  İlk 10 yükseklik: {heights[:10]}")
        print(f"  Son 10 yükseklik: {heights[-10:]}")
    
    # ========== 0534 HARDNESS ==========
    line_0534 = None
    for l in block:
        if l.startswith("0534,"):
            line_0534 = l
            break
    
    if line_0534:
        parts = line_0534.split(",")
        n = int(parts[1])
        hardness_raw = [float(x) for x in parts[2:2+n]]
        print(f"\n✅ 0534 HARDNESS:")
        print(f"  Katman sayısı: {n}")
        print(f"  İlk 10 sertlik: {hardness_raw[:10]}")
        print(f"  Son 10 sertlik: {hardness_raw[-10:]}")
        print(f"  Min: {min(hardness_raw)}, Max: {max(hardness_raw)}")