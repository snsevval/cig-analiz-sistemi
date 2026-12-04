# backend/risk_v1/test_risk_system.py

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from risk_v1.pro_parser import parse_pro_file, get_hs_summary
from risk_v1.slope_calculator import get_slope_from_open_elevation
from risk_v1.risk_analyzer import analyze_risk, get_risk_summary
import pandas as pd
from datetime import datetime, timedelta

def test_pro_parser():
    """
    PRO dosyası parsing testi
    """
    print("=" * 50)
    print("🧪 TEST 1: PRO Parser")
    print("=" * 50)
    
    # PRO dosyasının yolu
    pro_file = "C:/Users/sevval/Desktop/TUBITAK/meteosens-project/backend/output2/external_sim_1766751866.pro"
    
    # Parse et
    df = parse_pro_file(pro_file)
    
    if df.empty:
        print("❌ PRO dosyası parse edilemedi!")
        return None
    
    print(f"✅ PRO dosyası başarıyla parse edildi!")
    print(f"📊 Toplam {len(df)} timestamp var")
    print(f"\n📈 İlk 5 satır:")
    print(df.head())
    
    # Özet
    summary = get_hs_summary(df)
    print(f"\n📋 Özet:")
    for key, value in summary.items():
        print(f"  {key}: {value}")
    
    return df

def test_slope_calculator():
    """
    Slope hesaplama testi
    """
    print("\n" + "=" * 50)
    print("🧪 TEST 2: Slope Calculator")
    print("=" * 50)
    
    # Test koordinatları (Uludağ civarı)
    lat = 40.0969
    lon = 29.0889
    
    print(f"📍 Test Koordinatları: {lat}, {lon}")
    print("⏳ Slope hesaplanıyor...")
    
    slope = get_slope_from_open_elevation(lat, lon)
    
    print(f"✅ Slope: {slope}°")
    
    return slope

def test_risk_analyzer(hs_df, slope):
    """
    Risk analizi testi
    """
    print("\n" + "=" * 50)
    print("🧪 TEST 3: Risk Analyzer")
    print("=" * 50)
    
    # Fake weather data oluştur (test için)
    # Gerçekte NASA'dan gelecek
    print("⏳ Test weather data oluşturuluyor...")
    
    weather_data = []
    for idx, row in hs_df.iterrows():
        # Basit test verileri
        temp = -5 + (idx % 24) / 2  # -5°C ile +7°C arası
        wind = 10 + (idx % 12)      # 10-22 m/s arası
        
        weather_data.append({
            'timestamp': row['timestamp'],
            'temperature': temp,
            'wind_speed': wind
        })
    
    weather_df = pd.DataFrame(weather_data)
    
    print(f"✅ Weather data hazır: {len(weather_df)} satır")
    
    # Risk analizi
    print("⏳ Risk analizi yapılıyor...")
    risk_df = analyze_risk(hs_df, weather_df, slope)
    
    print(f"✅ Risk analizi tamamlandı!")
    print(f"\n📈 İlk 10 satır:")
    print(risk_df[['timestamp', 'temperature', 'wind_speed', 'hs_cm', 'risk_score', 'risk_level']].head(10))
    
    # Özet
    summary = get_risk_summary(risk_df)
    print(f"\n📋 Risk Özeti:")
    for key, value in summary.items():
        if key != 'critical_periods':
            print(f"  {key}: {value}")
    
    if summary.get('critical_periods'):
        print(f"\n⚠️  Kritik Dönemler:")
        for period in summary['critical_periods']:
            print(f"  • {period['timestamp']} - Risk: {period['risk_score']}/10 ({period['risk_level']})")
    
    return risk_df

def main():
    """
    Tüm testleri çalıştır
    """
    print("\n🚀 MeteoSens Risk Analiz Sistemi - Test\n")
    
    # Test 1: PRO Parser
    hs_df = test_pro_parser()
    if hs_df is None:
        print("\n❌ Test başarısız! PRO dosyası bulunamadı veya parse edilemedi.")
        return
    
    # Test 2: Slope Calculator
    slope = test_slope_calculator()
    
    # Test 3: Risk Analyzer
    risk_df = test_risk_analyzer(hs_df, slope)
    
    # Test sonucu
    print("\n" + "=" * 50)
    print("✅ TÜM TESTLER TAMAMLANDI!")
    print("=" * 50)
    
    # CSV olarak kaydet
    output_path = "C:/Users/sevval/Desktop/TUBITAK/meteosens-project/backend/risk_v1/test_output.csv"
    risk_df.to_csv(output_path, index=False)
    print(f"\n💾 Sonuçlar kaydedildi: {output_path}")

if __name__ == "__main__":
    main()