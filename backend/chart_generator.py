"""
Backend Chart Generator - Matplotlib ile grafik üretimi
"""

import matplotlib
matplotlib.use('Agg')  # GUI olmadan çalışır
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import numpy as np
from pathlib import Path
from typing import List, Dict
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Türkçe karakter desteği için font ayarı
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

def create_component_breakdown_chart(
    risk_data: List[Dict],
    output_path: str
) -> bool:
    """
    S + M → R bileşen grafiğini oluştur
    """
    try:
        # Veriyi hazırla (ilk 500 saat - grafik çok büyümesin)
        data = risk_data[:500]
        
        timestamps = []
        s_scores = []
        m_scores = []
        risk_scores = []
        
        for item in data:
            timestamps.append(item.get('timestamp', ''))
            s_scores.append(item.get('S_snowpack_instability_v3', 0))
            m_scores.append(item.get('M_meteo_trigger_v3', 0))
            risk_scores.append(item.get('risk_score_v3_0_100', 0))
        
        # Grafik oluştur
        fig, ax1 = plt.subplots(figsize=(16, 8), facecolor='#0f172a')
        ax1.set_facecolor('#0f172a')
        
        # İkinci Y ekseni
        ax2 = ax1.twinx()
        
        x = range(len(s_scores))
        
        # S ve M (0-1 arası, sol eksen)
        ax1.fill_between(x, s_scores, alpha=0.25, color='#3B82F6', label='S (Snowpack)')
        ax1.fill_between(x, m_scores, alpha=0.25, color='#8B5CF6', label='M (Meteo)')
        ax1.plot(x, s_scores, color='#3B82F6', linewidth=2.5)
        ax1.plot(x, m_scores, color='#8B5CF6', linewidth=2.5)
        
        # Risk (0-100 arası, sağ eksen)
        ax2.plot(x, risk_scores, color='#FB923C', linewidth=4, label='R (Final Risk)')
        
        # Eşik çizgileri (sağ eksen)
        ax2.axhline(y=20, color='#10B981', linestyle='--', alpha=0.6, linewidth=1.5)
        ax2.axhline(y=40, color='#FBBF24', linestyle='--', alpha=0.6, linewidth=1.5)
        ax2.axhline(y=60, color='#F97316', linestyle='--', alpha=0.6, linewidth=1.5)
        ax2.axhline(y=80, color='#EF4444', linestyle='--', alpha=0.6, linewidth=1.5)
        
        # Eksen ayarları
        ax1.set_xlabel('Zaman', fontsize=13, fontweight='bold', color='white')
        ax1.set_ylabel('S, M Skorları [0-1]', fontsize=13, fontweight='bold', color='#9CA3AF')
        ax2.set_ylabel('Risk Skoru [0-100]', fontsize=13, fontweight='bold', color='#FB923C')
        
        ax1.set_ylim(0, 1)
        ax2.set_ylim(0, 100)
        
        ax1.tick_params(axis='both', colors='#9CA3AF', labelsize=11)
        ax2.tick_params(axis='y', labelcolor='#FB923C', labelsize=11)
        
        # Grid
        ax1.grid(True, alpha=0.2, color='#374151')
        
        # Legend
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, 
                  loc='upper left', fontsize=11, facecolor='#1e293b', 
                  edgecolor='#374151', labelcolor='white')
        
        # Başlık
        plt.title('Bileşen Analizi: S + M → R', 
                 fontsize=16, fontweight='bold', pad=20, color='white')
        
        # Kaydet
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight', 
                   facecolor='#0f172a', edgecolor='none')
        plt.close()
        
        logger.info(f"✅ Component breakdown chart created")
        return True
        
    except Exception as e:
        logger.error(f"❌ Component breakdown chart failed: {e}")
        return False


def create_risk_timeseries_chart(
    risk_data: List[Dict],
    output_path: str
) -> bool:
    """
    Risk zaman serisi grafiği (günlük maksimum)
    """
    try:
        from collections import defaultdict
        
        # Günlük aggregate
        daily_data = defaultdict(list)
        
        for item in risk_data:
            timestamp = item.get('timestamp', '')
            if timestamp:
                date = timestamp.split('T')[0]
                risk = item.get('risk_score_v3_0_100', 0)
                daily_data[date].append(risk)
        
        dates = sorted(daily_data.keys())
        daily_max = [max(daily_data[d]) for d in dates]
        
        # Grafik
        fig, ax = plt.subplots(figsize=(16, 8), facecolor='#0f172a')
        ax.set_facecolor('#0f172a')
        
        x = range(len(daily_max))
        
        # Risk grafiği
        ax.fill_between(x, daily_max, alpha=0.25, color='#FB923C')
        ax.plot(x, daily_max, color='#FB923C', linewidth=3, 
               marker='o', markersize=5, markerfacecolor='#FB923C')
        
        # Eşik çizgileri
        ax.axhline(y=20, color='#10B981', linestyle='--', alpha=0.6, 
                  linewidth=1.5, label='Düşük (20)')
        ax.axhline(y=40, color='#FBBF24', linestyle='--', alpha=0.6, 
                  linewidth=1.5, label='Orta (40)')
        ax.axhline(y=60, color='#F97316', linestyle='--', alpha=0.6, 
                  linewidth=1.5, label='Yüksek (60)')
        ax.axhline(y=80, color='#EF4444', linestyle='--', alpha=0.6, 
                  linewidth=1.5, label='Çok Yüksek (80)')
        
        # Eksen ayarları
        ax.set_xlabel('Tarih', fontsize=13, fontweight='bold', color='white')
        ax.set_ylabel('Risk Skoru [0-100]', fontsize=13, fontweight='bold', color='#9CA3AF')
        ax.set_ylim(0, 100)
        
        # X ekseni etiketleri
        step = max(1, len(dates) // 15)
        ax.set_xticks(range(0, len(dates), step))
        ax.set_xticklabels([dates[i][5:] for i in range(0, len(dates), step)], 
                          rotation=45, color='#9CA3AF', fontsize=10)
        ax.tick_params(axis='y', colors='#9CA3AF', labelsize=11)
        
        # Grid
        ax.grid(True, alpha=0.2, color='#374151')
        
        # Legend
        ax.legend(loc='upper right', fontsize=11, facecolor='#1e293b', 
                 edgecolor='#374151', labelcolor='white')
        
        # Başlık
        plt.title('Risk Skoru (Günlük Maksimum)', 
                 fontsize=16, fontweight='bold', pad=20, color='white')
        
        # Kaydet
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight', 
                   facecolor='#0f172a', edgecolor='none')
        plt.close()
        
        logger.info(f"✅ Risk timeseries chart created")
        return True
        
    except Exception as e:
        logger.error(f"❌ Risk timeseries chart failed: {e}")
        return False


def create_meteo_charts(
    risk_data: List[Dict],
    output_dir: Path,
    timestamp: str
) -> Dict[str, str]:
    """
    3 meteorolojik grafik oluştur: Temperature, Snow Depth, Snow Change
    """
    charts = {}
    
    try:
        # Veriyi hazırla
        from collections import defaultdict
        
        daily_temp = defaultdict(list)
        daily_snow = defaultdict(list)
        daily_change = defaultdict(list)
        
        for item in risk_data:
            ts = item.get('timestamp', '')
            if ts:
                date = ts.split('T')[0]
                daily_temp[date].append(item.get('temperature', 0))
                daily_snow[date].append(item.get('hs_cm', 0))
                daily_change[date].append(item.get('hs_change_24h', 0))
        
        dates = sorted(daily_temp.keys())
        temp_avg = [np.mean(daily_temp[d]) for d in dates]
        snow_avg = [np.mean(daily_snow[d]) for d in dates]
        change_max = [max(daily_change[d]) for d in dates]
        
        x = range(len(dates))
        step = max(1, len(dates) // 15)
        
        # 1. TEMPERATURE
        fig, ax = plt.subplots(figsize=(15, 7), facecolor='#0f172a')
        ax.set_facecolor('#0f172a')
        
        ax.plot(x, temp_avg, color='#EF4444', linewidth=2.5, marker='o', markersize=4)
        ax.axhline(y=0, color='#6B7280', linestyle='--', alpha=0.7, linewidth=2)
        
        ax.set_xlabel('Tarih', fontsize=12, fontweight='bold', color='white')
        ax.set_ylabel('Sıcaklık (°C)', fontsize=12, fontweight='bold', color='#9CA3AF')
        ax.set_xticks(range(0, len(dates), step))
        ax.set_xticklabels([dates[i][5:] for i in range(0, len(dates), step)], 
                          rotation=45, color='#9CA3AF', fontsize=9)
        ax.tick_params(axis='y', colors='#9CA3AF')
        ax.grid(True, alpha=0.2, color='#374151')
        plt.title('Sıcaklık (°C)', fontsize=14, fontweight='bold', pad=15, color='white')
        plt.tight_layout()
        
        temp_path = output_dir / f"temperature_{timestamp}.png"
        plt.savefig(temp_path, dpi=150, bbox_inches='tight', 
                   facecolor='#0f172a', edgecolor='none')
        plt.close()
        charts['temperature'] = str(temp_path)
        
        # 2. SNOW DEPTH
        fig, ax = plt.subplots(figsize=(15, 7), facecolor='#0f172a')
        ax.set_facecolor('#0f172a')
        
        ax.fill_between(x, snow_avg, alpha=0.25, color='#3B82F6')
        ax.plot(x, snow_avg, color='#3B82F6', linewidth=2.5)
        
        ax.set_xlabel('Tarih', fontsize=12, fontweight='bold', color='white')
        ax.set_ylabel('Kar Derinliği (cm)', fontsize=12, fontweight='bold', color='#9CA3AF')
        ax.set_xticks(range(0, len(dates), step))
        ax.set_xticklabels([dates[i][5:] for i in range(0, len(dates), step)], 
                          rotation=45, color='#9CA3AF', fontsize=9)
        ax.tick_params(axis='y', colors='#9CA3AF')
        ax.grid(True, alpha=0.2, color='#374151')
        plt.title('Kar Derinliği (cm)', fontsize=14, fontweight='bold', pad=15, color='white')
        plt.tight_layout()
        
        snow_path = output_dir / f"snowDepth_{timestamp}.png"
        plt.savefig(snow_path, dpi=150, bbox_inches='tight', 
                   facecolor='#0f172a', edgecolor='none')
        plt.close()
        charts['snowDepth'] = str(snow_path)
        
        # 3. SNOW CHANGE
        fig, ax = plt.subplots(figsize=(15, 7), facecolor='#0f172a')
        ax.set_facecolor('#0f172a')
        
        colors = ['#3B82F6' if v >= 0 else '#EF4444' for v in change_max]
        ax.bar(x, change_max, color=colors, alpha=0.7, width=0.8)
        ax.axhline(y=30, color='#F97316', linestyle='--', alpha=0.6, linewidth=1.5)
        ax.axhline(y=50, color='#DC2626', linestyle='--', alpha=0.6, linewidth=1.5)
        
        ax.set_xlabel('Tarih', fontsize=12, fontweight='bold', color='white')
        ax.set_ylabel('24 Saatlik Kar Değişimi (cm)', fontsize=12, fontweight='bold', color='#9CA3AF')
        ax.set_xticks(range(0, len(dates), step))
        ax.set_xticklabels([dates[i][5:] for i in range(0, len(dates), step)], 
                          rotation=45, color='#9CA3AF', fontsize=9)
        ax.tick_params(axis='y', colors='#9CA3AF')
        ax.grid(True, alpha=0.2, color='#374151', axis='y')
        plt.title('24 Saatlik Kar Değişimi (cm)', fontsize=14, fontweight='bold', pad=15, color='white')
        plt.tight_layout()
        
        change_path = output_dir / f"snowChange_{timestamp}.png"
        plt.savefig(change_path, dpi=150, bbox_inches='tight', 
                   facecolor='#0f172a', edgecolor='none')
        plt.close()
        charts['snowChange'] = str(change_path)
        
        logger.info(f"✅ 3 meteo charts created")
        
    except Exception as e:
        logger.error(f"❌ Meteo charts failed: {e}")
    
    return charts


def generate_all_charts(
    risk_data: List[Dict],
    output_dir: Path,
    timestamp: str
) -> Dict[str, str]:
    """
    Tüm grafikleri oluştur
    """
    logger.info("📊 Generating backend charts with Matplotlib...")
    
    chart_paths = {}
    
    # 1. Component Breakdown
    path = output_dir / f"componentBreakdown_{timestamp}.png"
    if create_component_breakdown_chart(risk_data, str(path)):
        chart_paths['componentBreakdown'] = str(path)
    
    # 2. Risk Timeseries
    path = output_dir / f"mainRisk_{timestamp}.png"
    if create_risk_timeseries_chart(risk_data, str(path)):
        chart_paths['mainRisk'] = str(path)
    
    # 3-5. Meteo charts
    meteo_charts = create_meteo_charts(risk_data, output_dir, timestamp)
    chart_paths.update(meteo_charts)
    
    logger.info(f"✅ Total {len(chart_paths)} charts created")
    
    return chart_paths