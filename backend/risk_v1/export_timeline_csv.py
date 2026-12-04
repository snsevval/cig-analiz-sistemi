# backend/risk_v1/export_timeline_csv.py
"""
.pro dosyasından tüm timestamp'ler için risk skorlarını hesaplayıp CSV'ye export eder.
NiViz timeline ile karşılaştırma için kullanılır.

Kullanım:
    python export_timeline_csv.py <path_to_pro_file> <output_csv>
    
Örnek:
    python export_timeline_csv.py ../../data/pro/Uludag_2024.pro timeline_risk_v1.csv
"""

from __future__ import annotations
import sys
import csv
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

# risk_score_v1'i import et
from risk_score_v1 import calculate_risk_score_v1

def parse_pro_file(pro_path: Path) -> List[Dict]:
    """
    .pro dosyasını parse edip her timestamp için gerekli verileri çıkarır.
    
    Returns:
        List of dicts with keys: timestamp, class_raw, Sk38, Sn38, Sdef, z_Sk38_cm
    """
    results = []
    current_timestamp = None
    current_data = {}
    
    with open(pro_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            
            # Timestamp yakalama: [STATION PARAMETERS] altında 0500 satırı
            if line.startswith('0500'):
                parts = line.split(',')
                if len(parts) >= 2:
                    # Format: 0500,25.11.2024 06:00:00
                    date_str = parts[1].strip()
                    try:
                        current_timestamp = datetime.strptime(date_str, '%d.%m.%Y %H:%M:%S')
                        # Önceki timestamp'i kaydet
                        if current_data and 'timestamp' in current_data:
                            results.append(current_data.copy())
                        # Yeni timestamp için temiz başla
                        current_data = {'timestamp': current_timestamp}
                    except ValueError:
                        continue
            
            # 0530: stability_class_raw
            elif line.startswith('0530') and current_timestamp:
                parts = line.split(',')
                if len(parts) >= 2:
                    try:
                        current_data['class_raw'] = int(float(parts[1].strip()))
                    except (ValueError, IndexError):
                        pass
            
            # 0531: Sk38
            elif line.startswith('0531') and current_timestamp:
                parts = line.split(',')
                if len(parts) >= 2:
                    try:
                        current_data['Sk38'] = float(parts[1].strip())
                    except (ValueError, IndexError):
                        pass
            
            # 0532: Sn38
            elif line.startswith('0532') and current_timestamp:
                parts = line.split(',')
                if len(parts) >= 2:
                    try:
                        current_data['Sn38'] = float(parts[1].strip())
                    except (ValueError, IndexError):
                        pass
            
            # 0533: Sdef
            elif line.startswith('0533') and current_timestamp:
                parts = line.split(',')
                if len(parts) >= 2:
                    try:
                        current_data['Sdef'] = float(parts[1].strip())
                    except (ValueError, IndexError):
                        pass
            
            # 0506: z_Sk38 (derinlik)
            elif line.startswith('0506') and current_timestamp:
                parts = line.split(',')
                if len(parts) >= 2:
                    try:
                        depth_m = float(parts[1].strip())
                        current_data['z_Sk38_cm'] = depth_m * 100  # m -> cm
                    except (ValueError, IndexError):
                        pass
    
    # Son timestamp'i de ekle
    if current_data and 'timestamp' in current_data:
        results.append(current_data)
    
    return results

def export_to_csv(data: List[Dict], output_path: Path):
    """
    Parse edilmiş verileri CSV'ye export eder.
    """
    if not data:
        print("❌ Veri bulunamadı!")
        return
    
    fieldnames = [
        'timestamp',
        'class_raw',
        'cl_label',
        'Sk38',
        'Sn38', 
        'Sdef',
        'z_Sk38_cm',
        'risk_score',
        'risk_level',
        'base_from_cl',
        'idx_term',
        'depth_term'
    ]
    
    with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        
        for row_data in data:
            # Risk skoru hesapla
            risk_result = calculate_risk_score_v1(
                stability_class_raw=row_data.get('class_raw'),
                Sk38=row_data.get('Sk38'),
                Sn38=row_data.get('Sn38'),
                Sdef=row_data.get('Sdef'),
                z_Sk38_cm=row_data.get('z_Sk38_cm'),
                slab_hardness=None  # şu an kapalı
            )
            
            # CSV satırı oluştur
            csv_row = {
                'timestamp': row_data['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                'class_raw': row_data.get('class_raw', ''),
                'cl_label': risk_result['cl'],
                'Sk38': f"{row_data.get('Sk38', ''):.2f}" if row_data.get('Sk38') is not None else '',
                'Sn38': f"{row_data.get('Sn38', ''):.2f}" if row_data.get('Sn38') is not None else '',
                'Sdef': f"{row_data.get('Sdef', ''):.2f}" if row_data.get('Sdef') is not None else '',
                'z_Sk38_cm': f"{row_data.get('z_Sk38_cm', ''):.1f}" if row_data.get('z_Sk38_cm') is not None else '',
                'risk_score': f"{risk_result['score']:.3f}",
                'risk_level': risk_result['level'],
                'base_from_cl': f"{risk_result['components']['base_from_cl']:.2f}",
                'idx_term': f"{risk_result['components']['idx_term']:.3f}",
                'depth_term': f"{risk_result['components']['depth_term']:.2f}",
            }
            
            writer.writerow(csv_row)
    
    print(f"✅ CSV export tamamlandı: {output_path}")
    print(f"📊 Toplam {len(data)} timestamp işlendi")

def main():
    if len(sys.argv) < 3:
        print("Kullanım: python export_timeline_csv.py <pro_file> <output_csv>")
        print("Örnek: python export_timeline_csv.py ../../data/pro/Uludag_2024.pro timeline_v1.csv")
        sys.exit(1)
    
    pro_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    
    if not pro_path.exists():
        print(f"❌ .pro dosyası bulunamadı: {pro_path}")
        sys.exit(1)
    
    print(f"📂 .pro dosyası okunuyor: {pro_path}")
    data = parse_pro_file(pro_path)
    
    print(f"✅ {len(data)} timestamp parse edildi")
    
    if data:
        # İlk ve son timestamp'i göster
        print(f"📅 İlk timestamp: {data[0]['timestamp']}")
        print(f"📅 Son timestamp: {data[-1]['timestamp']}")
        
        # Örnek ilk 3 satır
        print("\n📋 Örnek veriler (ilk 3):")
        for i, row in enumerate(data[:3], 1):
            print(f"{i}. {row['timestamp']}: class={row.get('class_raw')}, Sk38={row.get('Sk38')}")
    
    print(f"\n💾 CSV export ediliyor: {output_path}")
    export_to_csv(data, output_path)
    
    print(f"\n🎯 Şimdi yapılacaklar:")
    print(f"1. CSV'yi aç: {output_path}")
    print(f"2. NiViz timeline grafiğiyle karşılaştır")
    print(f"3. cl_label ve risk_level eşleşmelerini kontrol et")

if __name__ == "__main__":
    main()