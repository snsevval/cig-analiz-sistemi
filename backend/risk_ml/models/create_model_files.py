import pandas as pd

# scaler_mean.csv
mean_data = {
    "proximity_14": 0.5,
    "hs_change_1d": 5.2,
    "wind_3d_max": 8.3,
    "toplam_yagis_mm": 3.1,
    "precip_3d_sum": 9.4,
    "ruzgar_yonu_deg": 180.0,
    "temp_range": 6.5,
    "yagis_tipi": 0.5,
    "ort_sicaklik_C": -2.5,
    "ruzgar_hizi_ms": 5.5,
    "max_sicaklik_C": 1.2,
    "min_sicaklik_C": -6.8,
    "kar_yuksekligi_cm": 120.0,
    "hs_change_3d": 15.0,
}

mean_df = pd.DataFrame(list(mean_data.items()), columns=["feature", "mean"])
mean_df.set_index("feature", inplace=True)
mean_df.to_csv("scaler_mean.csv")
print("✅ scaler_mean.csv oluşturuldu")

# scaler_std.csv
std_data = {
    "proximity_14": 0.3,
    "hs_change_1d": 8.5,
    "wind_3d_max": 4.2,
    "toplam_yagis_mm": 2.5,
    "precip_3d_sum": 7.8,
    "ruzgar_yonu_deg": 100.0,
    "temp_range": 3.2,
    "yagis_tipi": 0.5,
    "ort_sicaklik_C": 5.5,
    "ruzgar_hizi_ms": 3.2,
    "max_sicaklik_C": 4.8,
    "min_sicaklik_C": 5.2,
    "kar_yuksekligi_cm": 65.0,
    "hs_change_3d": 18.0,
}

std_df = pd.DataFrame(list(std_data.items()), columns=["feature", "std"])
std_df.set_index("feature", inplace=True)
std_df.to_csv("scaler_std.csv")
print("✅ scaler_std.csv oluşturuldu")

# model_intercept.csv
intercept_df = pd.DataFrame({"intercept": [-3.5]})
intercept_df.to_csv("model_intercept.csv", index=False)
print("✅ model_intercept.csv oluşturuldu")

# learned_feature_effects.csv
weights_data = {
    "proximity_14": 4.420339,
    "hs_change_1d": 0.699742,
    "wind_3d_max": 0.417967,
    "toplam_yagis_mm": 0.367816,
    "precip_3d_sum": 0.324447,
    "ruzgar_yonu_deg": 0.189629,
    "temp_range": 0.176779,
    "yagis_tipi": 0.149929,
    "ort_sicaklik_C": 0.139051,
    "ruzgar_hizi_ms": -0.076669,
    "max_sicaklik_C": -0.081248,
    "min_sicaklik_C": -0.183255,
    "kar_yuksekligi_cm": -0.192419,
    "hs_change_3d": -0.779688,
}

weights_df = pd.DataFrame(list(weights_data.items()), columns=["feature", "coef"])
weights_df.set_index("feature", inplace=True)
weights_df.to_csv("learned_feature_effects.csv")
print("✅ learned_feature_effects.csv oluşturuldu")

print("\n🎉 Tüm model dosyaları oluşturuldu!")