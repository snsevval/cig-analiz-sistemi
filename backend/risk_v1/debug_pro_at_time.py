from pathlib import Path
import re

def extract_time_block(full_text: str, target_line: str) -> str | None:
    """
    full_text içinde target_line (ör: '0500,04.02.2020 1:00:00') satırını bulur,
    o satırdan bir sonraki '0500,' satırına kadar olan kısmı block olarak döndürür.
    """
    start = full_text.find(target_line)
    if start == -1:
        return None

    # start'tan sonra bir sonraki 0500,'u ara (target'ın kendisi hariç)
    next_pos = full_text.find("\n0500,", start + 1)
    if next_pos == -1:
        # dosyanın son bloğu olabilir
        return full_text[start:]

    return full_text[start:next_pos]


pro_path = Path(r"C:\Users\sevval\Desktop\TUBITAK\meteosens-project\backend\output2\external_sim_1768999705.pro")  # kesin tam yol yaz
print("PRO PATH:", pro_path)
print("EXISTS:", pro_path.exists())
print("SIZE:", pro_path.stat().st_size if pro_path.exists() else None)

text = pro_path.read_text(encoding="utf-8", errors="ignore")
print("TEXT LEN:", len(text))
print("FIRST 300 CHARS:\n", text[:300])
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
    """
    DATA içinde her blok 0500 ile başlıyor.
    target_dt'e eşit olan bloğu bulup o bloğun satırlarını döndürür.
    """
    target_str = target_dt.strftime("%d.%m.%Y %H:%M:%S")
    i = 0
    while i < len(data_lines):
        if data_lines[i].startswith("0500,"):
            if target_str in data_lines[i]:
                # bu bloğu al: bir sonraki 0500'e kadar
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
            # 0530,8,profile_type,stability_class,z_Sdef,Sdef,z_Sn38,Sn38,z_Sk38,Sk38
            # index:   0  1      2          3            4    5      6     7     8     9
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

if __name__ == "__main__":
    pro_path = Path(r"C:\Users\sevval\Desktop\TUBITAK\meteosens-project\backend\output2\external_sim_1768999705.pro")
    text = pro_path.read_text(encoding="utf-8", errors="ignore")

    sections = parse_sections(text)
    print("Sections:", list(sections.keys()))

    header_preview = "\n".join(sections.get("HEADER", [])[:30])
    print("\n===== HEADER (first ~30 lines) =====")
    print(header_preview)

    
    target_dt = datetime.strptime("16.01.2020 21:00:00", "%d.%m.%Y %H:%M:%S")
    data_lines = sections.get("DATA", [])
    block = find_time_block(data_lines, target_dt)

    if not block:
        print("\n❌ Target time block not found:", target_dt)
    else:
        print("\n✅ Found block:", block[0])
        info0530 = extract_0530(block)
        print("\n0530 parsed:", info0530)

        target = "0500,16.01.2020 21:00:00"
block_text = extract_time_block(text, target)

if not block_text:
    print("❌ Block text could not be extracted")
    raise SystemExit(1)


def hardness_label(v: float) -> str:
    # Snowpack/NiViz hardness index mapping (common)
    # 1:F, 2:4F, 3:1F, 4:P, 5:K, 6:I
    mapping = {1: "F", 2: "4F", 3: "1F", 4: "P", 5: "K", 6: "I"}
    try:
        iv = int(round(float(v)))
        return mapping.get(iv, f"?({iv})")
    except Exception:
        return "NA"

def find_line_in_block(block_text: str, code_prefix: str) -> str | None:
    # code_prefix example: "0534," or "0513," etc.
    for line in block_text.splitlines():
        if line.startswith(code_prefix):
            return line.strip()
    return None

def parse_payload_numbers(line: str):
    """
    Given a line like: '0534,388,1,2,3,...'
    returns (n, values_as_str_list)
    """
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 3:
        return None, []
    try:
        n = int(parts[1])
    except:
        n = None
    values = parts[2:]
    return n, values

# ... senin kodun timestamp bloğunu bulunca elinde block_text var ya:
# örn: block_text = ... (0500 satırından bir sonraki 0500'a kadar olan kısım)

print("\n===== EXTRA CHECKS (same timestamp block) =====")

# 0501 heights
line_0501 = find_line_in_block(block_text, "0501,")
if line_0501:
    n, vals = parse_payload_numbers(line_0501)
    heights = [float(x) for x in vals[:10]]  # ilk 10 yeter
    print(f"0501 heights: n={n} first10={heights}")

# 0534 hardness
line_0534 = find_line_in_block(block_text, "0534,")
if line_0534:
    print("\n[RAW 0534 LINE first 200 chars]:")
    print(line_0534[:200])
    n, vals = parse_payload_numbers(line_0534)
    # bazı dosyalarda -1 gibi filler gelebilir, o yüzden float parse edip label basıyoruz
    hardness_vals = []
    hardness_labels = []
    for x in vals[:25]:  # ilk 25 katman
        try:
            fx = float(x)
            hardness_vals.append(fx)
            hardness_labels.append(hardness_label(fx))
        except:
            hardness_vals.append(None)
            hardness_labels.append("NA")
    print(f"0534 hardness: n={n}")
    print(f"  first25 raw   : {hardness_vals}")
    print(f"  first25 labels: {hardness_labels}")
else:
    print("0534 not found in this block")

# 0513 grain type (Swiss code as numeric)
line_0513 = find_line_in_block(block_text, "0513,")
if line_0513:
    n, vals = parse_payload_numbers(line_0513)
    # 0513 satırı bazen nElems+1 gibi gelebiliyor (sende 389 görünüyor)
    print(f"0513 grain_type: n={n} first25={vals[:25]}")
else:
    print("0513 not found in this block")
