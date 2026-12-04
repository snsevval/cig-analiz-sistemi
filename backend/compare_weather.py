"""
NASA Verisi vs Gerçek Hava Durumu Karşılaştırması
"""
import requests
from datetime import datetime

# Test koordinatları
LAT = 40.0969
LON = 29.0889
DATE = "2019-07-12"

print("🌤️  GERÇEK HAVA DURUMU KARŞILAŞTIRMASI")
print("=" * 70)
print(f"📍 Koordinat: {LAT}, {LON}")
print(f"📅 Tarih: {DATE}")
print(f"🗺️  En yakın şehir: Bursa yakınları")
print("=" * 70)

# NASA verisi (önceki testten)
print("\n📡 NASA POWER API VERİSİ:")
print("-" * 70)
print(f"   Sıcaklık: 11-33°C arası (Ort: 18.7°C)")
print(f"   Rüzgar: 0.3-6.6 m/s (Ort: 3.0 m/s)")
print(f"   Toplam yağış: 441.84 mm (18 günde)")
print(f"   Max anlık yağış: 19.12 mm")

# Kontrol kaynakları
print("\n" + "=" * 70)
print("🔍 GERÇEK VERİ KARŞILAŞTIRMA KAYNAKLARI:")
print("=" * 70)

sources = [
    {
        "name": "Visual Crossing Weather",
        "url": f"https://www.visualcrossing.com/weather-history/{LAT},{LON}/metric/{DATE}/{DATE}",
        "description": "Ücretsiz tarihsel hava durumu verisi (günlük 1000 sorgu)"
    },
    {
        "name": "Open-Meteo Archive",
        "url": f"https://archive-api.open-meteo.com/v1/archive?latitude={LAT}&longitude={LON}&start_date={DATE}&end_date={DATE}&hourly=temperature_2m,windspeed_10m,precipitation",
        "description": "ÜCRETSİZ! Saatlik tarihsel veri (2000'den beri)"
    },
    {
        "name": "Weatherstack (API Key gerekli)",
        "url": "https://weatherstack.com/",
        "description": "Aylık 100 ücretsiz sorgu"
    },
    {
        "name": "Türkiye MGM Arşivi",
        "url": "https://www.mgm.gov.tr/",
        "description": "Resmi meteoroloji verileri (manuel sorgu)"
    }
]

for i, source in enumerate(sources, 1):
    print(f"\n{i}. {source['name']}")
    print(f"   URL: {source['url']}")
    print(f"   📝 {source['description']}")

print("\n" + "=" * 70)
print("🤖 OTOMATİK KONTROL - OPEN-METEO İLE")
print("=" * 70)

try:
    # Open-Meteo API ile gerçek veriyi çek
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": DATE,
        "end_date": "2019-07-29",
        "hourly": "temperature_2m,windspeed_10m,precipitation",
        "timezone": "Europe/Istanbul"
    }
    
    print(f"\n📤 İstek gönderiliyor: {url}")
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    
    data = response.json()
    temps = data['hourly']['temperature_2m']
    winds = data['hourly']['windspeed_10m']
    precips = data['hourly']['precipitation']
    
    # İstatistikler
    valid_temps = [t for t in temps if t is not None]
    valid_winds = [w for w in winds if w is not None]
    valid_precips = [p for p in precips if p is not None]
    
    print(f"\n✅ Open-Meteo Verileri (18 gün):")
    print(f"   Sıcaklık: {min(valid_temps):.1f}-{max(valid_temps):.1f}°C (Ort: {sum(valid_temps)/len(valid_temps):.1f}°C)")
    print(f"   Rüzgar: {min(valid_winds):.1f}-{max(valid_winds):.1f} m/s (Ort: {sum(valid_winds)/len(valid_winds):.1f} m/s)")
    print(f"   Toplam yağış: {sum(valid_precips):.2f} mm")
    
    print("\n" + "=" * 70)
    print("📊 KARŞILAŞTIRMA")
    print("=" * 70)
    
    # NASA vs Open-Meteo
    nasa_temp_min, nasa_temp_max, nasa_temp_avg = 10.5, 33.2, 18.7
    om_temp_min = min(valid_temps)
    om_temp_max = max(valid_temps)
    om_temp_avg = sum(valid_temps) / len(valid_temps)
    
    print(f"\n🌡️  SICAKLIK:")
    print(f"   NASA:       Min: {nasa_temp_min:.1f}°C | Max: {nasa_temp_max:.1f}°C | Ort: {nasa_temp_avg:.1f}°C")
    print(f"   Open-Meteo: Min: {om_temp_min:.1f}°C | Max: {om_temp_max:.1f}°C | Ort: {om_temp_avg:.1f}°C")
    
    temp_diff = abs(nasa_temp_avg - om_temp_avg)
    if temp_diff < 2:
        print(f"   ✅ Ortalama fark: {temp_diff:.1f}°C (UYUMLU)")
    elif temp_diff < 5:
        print(f"   ⚠️  Ortalama fark: {temp_diff:.1f}°C (KABUL EDİLEBİLİR)")
    else:
        print(f"   ❌ Ortalama fark: {temp_diff:.1f}°C (FARKLILIK VAR!)")
    
    nasa_wind_avg = 3.0
    om_wind_avg = sum(valid_winds) / len(valid_winds)
    
    print(f"\n💨 RÜZGAR:")
    print(f"   NASA:       Ort: {nasa_wind_avg:.1f} m/s")
    print(f"   Open-Meteo: Ort: {om_wind_avg:.1f} m/s")
    
    wind_diff = abs(nasa_wind_avg - om_wind_avg)
    if wind_diff < 1:
        print(f"   ✅ Fark: {wind_diff:.1f} m/s (UYUMLU)")
    elif wind_diff < 2:
        print(f"   ⚠️  Fark: {wind_diff:.1f} m/s (KABUL EDİLEBİLİR)")
    else:
        print(f"   ❌ Fark: {wind_diff:.1f} m/s (FARKLILIK VAR!)")
    
    nasa_precip = 441.84
    om_precip = sum(valid_precips)
    
    print(f"\n🌧️  YAĞIŞ:")
    print(f"   NASA:       {nasa_precip:.2f} mm")
    print(f"   Open-Meteo: {om_precip:.2f} mm")
    
    # ⚠️ YAĞIŞ ÇOK YÜKSEK!
    if nasa_precip > 200:
        print(f"\n   ⚠️  DİKKAT: NASA yağış verisi çok yüksek!")
        print(f"   → 18 günde 441mm = günde 24.5mm ortalama")
        print(f"   → Bu çok yağışlı bir dönem olmalı")
        print(f"   → 12-29 Temmuz 2019 Bursa'da yağmurlu muydu?")
    
    precip_diff_pct = abs(nasa_precip - om_precip) / max(nasa_precip, om_precip) * 100
    if precip_diff_pct < 20:
        print(f"   ✅ Fark: %{precip_diff_pct:.1f} (UYUMLU)")
    elif precip_diff_pct < 50:
        print(f"   ⚠️  Fark: %{precip_diff_pct:.1f} (FARKLILIK VAR)")
    else:
        print(f"   ❌ Fark: %{precip_diff_pct:.1f} (ÇOK FARKLI!)")
    
    print("\n" + "=" * 70)
    print("📝 SONUÇ VE ÖNERİLER")
    print("=" * 70)
    
    if temp_diff < 3 and wind_diff < 2:
        print("\n✅ NASA POWER verisi güvenilir görünüyor!")
        print("   Sıcaklık ve rüzgar değerleri Open-Meteo ile uyumlu.")
    else:
        print("\n⚠️  NASA POWER verisi dikkatle kullanılmalı!")
        print("   Bazı farklılıklar var, doğrulama yapılmalı.")
    
    if nasa_precip > 200:
        print("\n⚠️  YAĞIŞ VERİSİ ŞÜPHELİ:")
        print("   → NASA yağış verisi normalden yüksek")
        print("   → MGM arşivinden kontrol edilmeli")
        print("   → Risk hesabında yağışa fazla ağırlık verme!")

except Exception as e:
    print(f"\n❌ Open-Meteo kontrolü başarısız: {e}")
    print("\nManuel kontrol önerileri:")
    print("1. https://www.visualcrossing.com adresine git")
    print("2. Koordinat gir: 40.0969, 29.0889")
    print("3. Tarih seç: 12-29 Temmuz 2019")
    print("4. NASA verileriyle karşılaştır")

print("\n" + "=" * 70)
print("🌐 BAŞKA KAYNAKLARLA DA KONTROL ET:")
print("=" * 70)
print("\n1. MGM Resmi Arşivi:")
print("   https://www.mgm.gov.tr/")
print("   → Bursa istasyonu verilerini iste")
print("\n2. Timeanddate.com:")
print("   https://www.timeanddate.com/weather/@40.0969,29.0889/historic")
print("\n3. Wunderground History:")
print("   https://www.wunderground.com/history/")