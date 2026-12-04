"""
NASA POWER API Veri Kontrolü - Basit Test
"""
import requests
import json

# Test koordinatları (Erzurum yakınları)
LAT = 40.0969
LON = 29.0889

# Test tarihleri
START = "20190712"  # 12 Temmuz 2019
END = "20190729"    # 29 Temmuz 2019

print("🌍 NASA POWER API VERİ KONTROLÜ")
print("=" * 60)
print(f"📍 Koordinat: {LAT}, {LON}")
print(f"📅 Tarih: {START} - {END}")
print("=" * 60)

# NASA API URL
url = 'https://power.larc.nasa.gov/api/temporal/hourly/point'

# Parametreler
params = {
    'parameters': 'T2M,RH2M,WS10M,WD10M,PRECTOTCORR,ALLSKY_SFC_SW_DWN',
    'community': 'RE',
    'longitude': LON,
    'latitude': LAT,
    'start': START,
    'end': END,
    'format': 'JSON',
    'time-standard': 'UTC'
}

print("\n📤 İstek gönderiliyor...")
print(f"URL: {url}")
print(f"Parametreler: {json.dumps(params, indent=2)}")

try:
    # İstek gönder
    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()
    
    print("\n✅ İstek başarılı!")
    print(f"Status Code: {response.status_code}")
    
    # JSON'u parse et
    data = response.json()
    
    # Sıcaklık verisi
    temperature_data = data['properties']['parameter']['T2M']
    wind_speed_data = data['properties']['parameter']['WS10M']
    wind_dir_data = data['properties']['parameter']['WD10M']
    precip_data = data['properties']['parameter']['PRECTOTCORR']
    
    print("\n" + "=" * 60)
    print("📊 VERİ İSTATİSTİKLERİ")
    print("=" * 60)
    
    print(f"\n🌡️  SICAKLIK (T2M):")
    print(f"   Toplam kayıt: {len(temperature_data)}")
    
    # İlk 5 kayıt
    print(f"   İlk 5 kayıt:")
    for i, (timestamp, temp) in enumerate(list(temperature_data.items())[:5]):
        # Timestamp formatı: 2019071200 (YYYYMMDDHH)
        year = timestamp[:4]
        month = timestamp[4:6]
        day = timestamp[6:8]
        hour = timestamp[8:10]
        readable = f"{year}-{month}-{day} {hour}:00"
        print(f"      {i+1}. {readable} → {temp}°C")
    
    # Min/Max
    temps = [float(v) for v in temperature_data.values() if v != -999]
    print(f"   Min sıcaklık: {min(temps):.1f}°C")
    print(f"   Max sıcaklık: {max(temps):.1f}°C")
    print(f"   Ortalama: {sum(temps)/len(temps):.1f}°C")
    
    print(f"\n💨 RÜZGAR HIZI (WS10M):")
    print(f"   Toplam kayıt: {len(wind_speed_data)}")
    winds = [float(v) for v in wind_speed_data.values() if v != -999]
    print(f"   Min: {min(winds):.1f} m/s")
    print(f"   Max: {max(winds):.1f} m/s")
    print(f"   Ortalama: {sum(winds)/len(winds):.1f} m/s")
    
    print(f"\n🌀 RÜZGAR YÖNÜ (WD10M):")
    print(f"   Toplam kayıt: {len(wind_dir_data)}")
    print(f"   İlk 3 değer: {list(wind_dir_data.values())[:3]}")
    
    print(f"\n🌧️  YAĞIŞ (PRECTOTCORR):")
    print(f"   Toplam kayıt: {len(precip_data)}")
    precips = [float(v) for v in precip_data.values() if v != -999]
    print(f"   Toplam yağış: {sum(precips):.2f} mm")
    print(f"   Max anlık yağış: {max(precips):.2f} mm")
    
    print("\n" + "=" * 60)
    print("✅ SONUÇ: NASA API'den veri başarıyla alındı!")
    print("=" * 60)
    
    # Veriyi kaydet (isteğe bağlı)
    with open('nasa_test_data.json', 'w') as f:
        json.dump(data, f, indent=2)
    print("\n💾 Veriler 'nasa_test_data.json' dosyasına kaydedildi")
    
except requests.exceptions.Timeout:
    print("❌ HATA: İstek zaman aşımına uğradı (60 saniye)")
    print("   → İnternet bağlantınızı kontrol edin")
    
except requests.exceptions.RequestException as e:
    print(f"❌ HATA: İstek başarısız - {e}")
    print("   → NASA API erişilemeyebilir")
    
except KeyError as e:
    print(f"❌ HATA: Beklenen veri bulunamadı - {e}")
    print("   → API yanıt formatı değişmiş olabilir")
    
except Exception as e:
    print(f"❌ HATA: Beklenmeyen hata - {e}")
    import traceback
    traceback.print_exc()