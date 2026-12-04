"""
DataFrame İçerik Görüntüleyici - Risk Analizi Debug
"""
import requests
import json
import pandas as pd

# Test parametreleri - PRO dosyasından gerçek tarihler
LAT = 38.129
LON = 42.808
START = "2019-11-22T00:00:00"
END = "2020-02-09T23:59:59"

API_URL = "http://localhost:5001/api/risk/analyze"

print("🔍 DATAFRAME İÇERİK GÖRÜNTÜLEYICI")
print("=" * 80)

# Risk analizi yap
print(f"\n📤 Risk analizi isteniyor...")
print(f"   Koordinat: {LAT}, {LON}")
print(f"   Tarih: {START} → {END}")

try:
    response = requests.post(API_URL, json={
        "latitude": LAT,
        "longitude": LON,
        "start_date": START,
        "end_date": END
    }, timeout=120)
    
    response.raise_for_status()
    data = response.json()
    
    print(f"✅ Analiz tamamlandı!")
    print(f"📊 Toplam kayıt: {data['total_records']}")
    
    # DataFrame'e çevir
    df = pd.DataFrame(data['risk_data'])
    
    print("\n" + "=" * 80)
    print("📊 DATAFRAME BİLGİLERİ")
    print("=" * 80)
    
    print(f"\n📏 Boyut: {df.shape[0]} satır × {df.shape[1]} kolon")
    print(f"\n📋 Kolonlar ({len(df.columns)} adet):")
    for i, col in enumerate(df.columns, 1):
        dtype = df[col].dtype
        null_count = df[col].isnull().sum()
        print(f"   {i:2d}. {col:25s} | Tip: {str(dtype):10s} | Null: {null_count}")
    
    # Snowpack ve yağış kontrolü
    print("\n" + "=" * 80)
    print("🔍 YENİ KOLONLAR KONTROLÜ")
    print("=" * 80)
    
    if 'Sk38' in df.columns:
        print(f"\n✅ Sk38 VAR!")
        print(f"   Min: {df['Sk38'].min():.3f}")
        print(f"   Max: {df['Sk38'].max():.3f}")
        print(f"   Ortalama: {df['Sk38'].mean():.3f}")
        print(f"   Null: {df['Sk38'].isnull().sum()}")
    else:
        print("\n❌ Sk38 YOK!")
    
    if 'precip_24h' in df.columns:
        print(f"\n✅ precip_24h VAR!")
        print(f"   Toplam: {df['precip_24h'].sum():.1f} mm")
        print(f"   Max: {df['precip_24h'].max():.1f} mm")
    else:
        print("\n❌ precip_24h YOK!")
    
    print("\n" + "=" * 80)
    print("📊 İLK 10 SATIR")
    print("=" * 80)
    
    # İlk 10 satırı göster
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.max_colwidth', 20)
    
    print(df.head(10).to_string())
    
    print("\n" + "=" * 80)
    print("📈 İSTATİSTİKLER")
    print("=" * 80)
    
    # Sayısal kolonlar için istatistikler
    numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
    print(f"\n📊 Sayısal kolonlar ({len(numeric_cols)} adet):\n")
    print(df[numeric_cols].describe().to_string())
    
    print("\n" + "=" * 80)
    print("🎯 RİSK SKORLARI KARŞILAŞTIRMA")
    print("=" * 80)
    
    print(f"\n📋 KURAL TABANLI RİSK (risk_score):")
    print(f"   Min:      {df['risk_score'].min():.2f}")
    print(f"   Max:      {df['risk_score'].max():.2f}")
    print(f"   Ortalama: {df['risk_score'].mean():.2f}")
    print(f"   Medyan:   {df['risk_score'].median():.2f}")
    
    print(f"\n🤖 ML TABANLI RİSK (ml_risk_score):")
    print(f"   Min:      {df['ml_risk_score'].min():.2f}")
    print(f"   Max:      {df['ml_risk_score'].max():.2f}")
    print(f"   Ortalama: {df['ml_risk_score'].mean():.2f}")
    print(f"   Medyan:   {df['ml_risk_score'].median():.2f}")
    
    print(f"\n📊 Risk Skoru Farkı (ML - Kural):")
    df['risk_diff'] = df['ml_risk_score'] - df['risk_score']
    print(f"   Ortalama fark: {df['risk_diff'].mean():.2f}")
    print(f"   Max fark:      {df['risk_diff'].max():.2f}")
    print(f"   Min fark:      {df['risk_diff'].min():.2f}")
    
    print("\n" + "=" * 80)
    print("🔍 ÖRNEK SATIRLAR (Yüksek Risk)")
    print("=" * 80)
    
    # En yüksek riskli 5 satır
    high_risk = df.nlargest(5, 'risk_score')
    
    print("\n📌 En yüksek 5 kural tabanlı risk:")
    for idx, row in high_risk.iterrows():
        print(f"\n   {row['timestamp']}")
        print(f"   ├─ Risk (Kural): {row['risk_score']:.1f}/10")
        print(f"   ├─ Risk (ML):    {row['ml_risk_score']:.1f}/10")
        print(f"   ├─ Kar:          {row['hs_cm']:.0f} cm")
        print(f"   ├─ 24h Kar Artış: {row.get('hs_change_24h', 0):.1f} cm")
        print(f"   ├─ Sıcaklık:     {row['temperature']:.1f}°C")
        print(f"   ├─ Rüzgar:       {row['wind_speed']:.1f} m/s ({row['wind_direction']:.0f}°)")
        
        # Snowpack stability (varsa)
        if 'Sk38' in row and pd.notna(row['Sk38']):
            print(f"   ├─ Sk38:         {row['Sk38']:.2f} (düşük=tehlikeli)")
            print(f"   ├─ z_Sk38:       {row.get('z_Sk38', 0):.0f} cm")
            print(f"   ├─ Stability:    {row.get('stability_class', 'unknown')}")
        
        # Yağış (varsa)
        if 'precip_24h' in row:
            print(f"   ├─ 24h Yağış:    {row.get('precip_24h', 0):.1f} mm")
        
        print(f"   ├─ Eğim:         {row['slope']:.1f}°")
        print(f"   └─ Yamaç:        {row['aspect_name']}")
    
    print("\n" + "=" * 80)
    print("💾 DATAFRAME KAYDET")
    print("=" * 80)
    
    # CSV'ye kaydet
    csv_file = "risk_dataframe.csv"
    df.to_csv(csv_file, index=False)
    print(f"\n✅ DataFrame CSV'ye kaydedildi: {csv_file}")
    
    # Excel'e kaydet (daha okunabilir)
    excel_file = "risk_dataframe.xlsx"
    df.to_excel(excel_file, index=False, engine='openpyxl')
    print(f"✅ DataFrame Excel'e kaydedildi: {excel_file}")
    
    print("\n📂 Dosyaları şu programlarla açabilirsin:")
    print(f"   • Excel: {excel_file}")
    print(f"   • Notepad/VSCode: {csv_file}")
    
except requests.exceptions.ConnectionError:
    print("\n❌ HATA: API'ye bağlanılamadı!")
    print("   → api.py çalışıyor mu kontrol et:")
    print("   → python api.py")
    
except Exception as e:
    print(f"\n❌ HATA: {e}")
    import traceback
    traceback.print_exc()