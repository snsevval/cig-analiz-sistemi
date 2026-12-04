"""
AGENT 4: PDF GENERATION AGENT
7-8 sayfalık profesyonel akademik PDF oluşturma uzmanı (Risk Grafiği ile)
"""

import logging
import os
from pathlib import Path
from datetime import datetime
from typing import Dict
from PIL import Image

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
    PageBreak, Table, TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)


class PDFGenerationAgent:
    """7-8 sayfalık profesyonel akademik PDF oluşturan agent"""
    
    def __init__(self, output_dir: Path):
        self.name = "PDFAgent"
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"✅ {self.name} initialized")
    
    def create_academic_pdf(
        self,
        report_text: str,
        station_name: str,
        timeline_img: str,
        profile_img: str,
        analysis_data: Dict,
        timeline_analysis: str = "",
        profile_analysis: str = "",
        risk_chart_path: str = None,        # ← YENİ: Risk grafiği PNG
        risk_summary: Dict = None,          # ← YENİ: Risk özeti
        slope: float = 0,                   # ← YENİ: Eğim
        aspect_name: str = "Bilinmiyor"     # ← YENİ: Yamaç yönü
    ) -> str:
        """
        7-8 sayfalık akademik PDF oluştur (risk grafiği eklenerek)
        
        SAYFA 1: Kapak + Özet Bilgiler
        SAYFA 2-3: Ana Rapor (LLM)
        SAYFA 4: Timeline Grafiği + Analiz
        SAYFA 5: Profile Grafiği + Analiz
        🆕 SAYFA 6: RİSK GRAFİĞİ + Risk Analizi (YENİ!)
        SAYFA 7-8: Detaylı Değerlendirme + Sonuç
        """
        logger.info(f"📄 [{self.name}] Creating academic PDF with risk analysis...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_path = self.output_dir / f"report_{station_name}_{timestamp}.pdf"
        
        # PDF document oluştur
        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            topMargin=0.5 * inch,
            bottomMargin=0.5 * inch,
            leftMargin=0.6 * inch,
            rightMargin=0.6 * inch
        )
        
        # Stiller
        styles = self._create_styles()
        
        # Story (PDF içeriği)
        story = []
        
        # ============ SAYFA 1: KAPAK ============
        story.extend(self._create_cover_page(
            station_name,
            analysis_data,
            styles
        ))
        
        # ============ SAYFA 2-3: ANA RAPOR ============
        story.append(PageBreak())
        story.append(Paragraph("DETAYLI DEĞERLENDİRME RAPORU", styles["heading"]))
        story.extend(self._create_report_section(report_text, styles))
        
        # ============ SAYFA 4: TIMELINE ============
        story.append(PageBreak())
        story.append(Paragraph("Timeline View - Kar Örtüsü Evrimi", styles["subheading"]))
        story.extend(self._create_graph_section(
            timeline_img,
            timeline_analysis,
            styles
        ))
        
        # ============ SAYFA 5: PROFILE ============
        story.append(PageBreak())
        story.append(Paragraph("Profile View - Kar Katmanı Yapısı", styles["subheading"]))
        story.extend(self._create_graph_section(
            profile_img,
            profile_analysis,
            styles
        ))
        
        # ============  SAYFA 6: RİSK GRAFİĞİ !!!!! ============
        if risk_chart_path and os.path.exists(risk_chart_path):
            story.append(PageBreak())
            story.append(Paragraph("Çığ Risk Analizi", styles["heading"]))
            story.extend(self._create_risk_section(
                risk_chart_path,
                risk_summary,
                slope,
                aspect_name,
                styles
            ))
        
        # ============ SAYFA 7-8: KAPSAMLI DEĞERLENDİRME ============
        story.append(PageBreak())
        story.append(Paragraph(
            "KAPSAMLI RİSK DEĞERLENDİRMESİ VE TAVSİYELER",
            styles["heading"]
        ))
        story.extend(self._create_final_evaluation(analysis_data, styles))
        
        # Footer
        story.append(Spacer(1, 0.2 * inch))
        story.append(Paragraph(
            "<i>Bu rapor MeteoSens Multi-Agent AI Sistemi ile oluşturulmuştur. © 2025</i>",
            styles["footer"]
        ))
        
        # PDF'i oluştur
        doc.build(story)
        logger.info(f"✅ PDF created: {pdf_path.name}")
        
        # PDF'i otomatik aç
        try:
            import webbrowser
            import time
            time.sleep(0.5)
            webbrowser.open(str(pdf_path))
            logger.info(f"🌐 PDF opened: {pdf_path.name}")
        except Exception as e:
            logger.error(f"PDF open error: {e}")
        
        return str(pdf_path)
    
    def _create_styles(self) -> Dict:
        """PDF stilleri oluştur"""
        styles = getSampleStyleSheet()
        
        # Font ayarları
        try:
            arial_path = Path("C:/Windows/Fonts/arial.ttf")
            arial_bold = Path("C:/Windows/Fonts/arialbd.ttf")
            if arial_path.exists():
                pdfmetrics.registerFont(TTFont("Arial", str(arial_path)))
                pdfmetrics.registerFont(TTFont("Arial-Bold", str(arial_bold)))
                title_font = "Arial-Bold"
                body_font = "Arial"
            else:
                title_font = "Helvetica-Bold"
                body_font = "Helvetica"
        except:
            title_font = "Helvetica-Bold"
            body_font = "Helvetica"
        
        return {
            "title": ParagraphStyle(
                "Title",
                parent=styles["Title"],
                fontSize=16,
                textColor=HexColor("#1a1a1a"),
                spaceAfter=8,
                alignment=TA_CENTER,
                fontName=title_font,
                leading=20
            ),
            "heading": ParagraphStyle(
                "Heading",
                parent=styles["Heading1"],
                fontSize=12,
                textColor=HexColor("#1e40af"),
                spaceAfter=10,
                spaceBefore=12,
                fontName=title_font,
                leading=16
            ),
            "subheading": ParagraphStyle(
                "SubHeading",
                parent=styles["Normal"],
                fontSize=11,
                textColor=HexColor("#1e40af"),
                spaceAfter=6,
                spaceBefore=6,
                fontName=title_font,
                leading=14
            ),
            "body": ParagraphStyle(
                "Body",
                parent=styles["Normal"],
                fontSize=11,
                leading=16,
                spaceAfter=10,
                alignment=TA_JUSTIFY,
                fontName=body_font,
                textColor=HexColor("#000000")
            ),
            "footer": ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                fontSize=9,
                textColor=HexColor("#666666"),
                alignment=TA_CENTER,
                fontName=body_font
            )
        }
    
    def _create_cover_page(self, station_name: str, analysis_data: Dict, styles: Dict):
        """Kapak sayfası oluştur"""
        elements = []
        
        # Başlık
        elements.append(Paragraph(
            "SNOWPACK SİMÜLASYON ANALİZİ VE ÇIĞ RİSK DEĞERLENDİRMESİ",
            styles["title"]
        ))
        elements.append(Spacer(1, 0.1 * inch))
        
        # İstasyon bilgisi
        elements.append(Paragraph(
            f"İstasyon: {station_name}",
            ParagraphStyle(
                "Subtitle",
                parent=styles["body"],
                fontSize=11,
                alignment=TA_CENTER,
                fontName="Arial-Bold" if "Arial-Bold" in styles["title"].fontName else "Helvetica-Bold"
            )
        ))
        elements.append(Spacer(1, 0.15 * inch))
        
        # Özet tablo
        metadata_data = [
            ["İstasyon", station_name],
            ["Tarih Aralığı", analysis_data.get("date_range", "N/A")],
            ["Risk Seviyesi", analysis_data.get("risk_level", "N/A")],
            ["Rapor Tarihi", datetime.now().strftime("%d.%m.%Y %H:%M")],
            ["Analiz Türü", "SNOWPACK Simülasyonu + AI Analizi"]
        ]
        
        table = Table(metadata_data, colWidths=[1.8 * inch, 4.2 * inch])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), HexColor("#f5f5f5")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("FONTNAME", (0, 0), (0, -1), "Arial-Bold" if "Arial-Bold" in styles["title"].fontName else "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 11),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#cccccc"))
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 0.15 * inch))
        
        # Temel bulgular
        elements.append(Paragraph("Temel Bulgular", styles["subheading"]))
        
        very_high = analysis_data.get("very_high_risk_percentage", 0)
        high = analysis_data.get("high_risk_percentage", 0)
        risk = analysis_data.get("risk_level", "")
        
        summary_text = (
            f"Analiz dönemi içerisinde kar örtüsü dinamik bir yapı göstermiştir. "
            f"En yüksek risk seviyeleri %{very_high:.1f} oranında tespit edilmiştir. "
            f"Genel risk seviyesi {risk.lower()} olarak belirlenmiştir. "
            f"Kar katmanlarının bileşimi ve meteorolojik koşullar birlikte değerlendirilmiş, "
            f"detaylı analiz sonuçları raporda sunulmuştur."
        )
        
        elements.append(Paragraph(summary_text, styles["body"]))
        
        return elements
    
    def _create_report_section(self, report_text: str, styles: Dict):
        """Ana rapor bölümü"""
        elements = []
        
        # Raporu paragraflara böl
        for block in report_text.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            elements.append(Paragraph(block.replace("\n", " "), styles["body"]))
        
        return elements
    
    def _create_graph_section(self, img_path: str, analysis_text: str, styles: Dict):
        """Grafik + analiz bölümü"""
        elements = []
        
        # Grafik
        if os.path.exists(img_path):
            img_pil = Image.open(img_path)
            w, h = img_pil.size
            aspect = h / w
            display_width = 5.8 * inch
            display_height = display_width * aspect
            
            if display_height > 2.8 * inch:
                display_height = 2.8 * inch
                display_width = display_height / aspect
            
            img = RLImage(str(img_path), width=display_width, height=display_height)
            elements.append(img)
            elements.append(Spacer(1, 0.1 * inch))
        
        # Analiz metni
        if analysis_text:
            for para in analysis_text.split("\n\n"):
                para = para.strip()
                if para:
                    elements.append(Paragraph(para, styles["body"]))
        
        return elements
    
    def _create_risk_section(self, risk_chart_path: str, risk_summary: Dict, slope: float, aspect_name: str, styles: Dict):
        """ Risk grafiği + analiz bölümü"""
        elements = []
        
        # Risk grafiği
        if os.path.exists(risk_chart_path):
            img_pil = Image.open(risk_chart_path)
            w, h = img_pil.size
            aspect = h / w
            display_width = 6.5 * inch
            display_height = display_width * aspect
            
            if display_height > 3.5 * inch:
                display_height = 3.5 * inch
                display_width = display_height / aspect
            
            img = RLImage(str(risk_chart_path), width=display_width, height=display_height)
            elements.append(img)
            elements.append(Spacer(1, 0.15 * inch))
        
        # Risk özet tablosu
        if risk_summary:
            elements.append(Paragraph("Risk Analizi Özeti", styles["subheading"]))
            
            risk_table_data = [
                ["Eğim", f"{slope:.1f}°"],
                ["Yamaç Yönü", aspect_name],
                ["Maksimum Risk", f"{risk_summary.get('max_risk_score', 0)}/10"],
                ["Ortalama Risk", f"{risk_summary.get('avg_risk_score', 0):.2f}/10"],
                ["Yüksek Risk Saatleri", f"{risk_summary.get('high_risk_hours', 0)} saat"],
                ["Çok Yüksek Risk Saatleri", f"{risk_summary.get('very_high_risk_hours', 0)} saat"]
            ]
            
            risk_table = Table(risk_table_data, colWidths=[2.5 * inch, 4.0 * inch])
            risk_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#f5f5f5")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, 0), (0, -1), "Arial-Bold" if "Arial-Bold" in styles["title"].fontName else "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#cccccc")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
            ]))
            
            elements.append(risk_table)
            elements.append(Spacer(1, 0.15 * inch))
            
            # Risk dağılımı
            risk_dist = risk_summary.get('risk_distribution', {})
            if risk_dist:
                elements.append(Paragraph("Risk Seviyesi Dağılımı", styles["subheading"]))
                
                dist_text = (
                    f"<b>Çok Düşük:</b> {risk_dist.get('very_low', 0)} saat<br/>"
                    f"<b>Düşük:</b> {risk_dist.get('low', 0)} saat<br/>"
                    f"<b>Orta:</b> {risk_dist.get('moderate', 0)} saat<br/>"
                    f"<b>Yüksek:</b> {risk_dist.get('high', 0)} saat<br/>"
                    f"<b>Çok Yüksek:</b> {risk_dist.get('very_high', 0)} saat"
                )
                
                elements.append(Paragraph(dist_text, styles["body"]))
        
        return elements
    
    def _create_final_evaluation(self, analysis_data: Dict, styles: Dict):
        """Kapsamlı değerlendirme bölümü"""
        elements = []
        
        risk = analysis_data.get("risk_level", "")
        very_high = analysis_data.get("very_high_risk_percentage", 0)
        high = analysis_data.get("high_risk_percentage", 0)
        dominant = analysis_data.get("dominant_types", [])
        
        # Risk faktörleri
        elements.append(Paragraph("RİSK FAKTÖRLERİ VE ANALİZİ", styles["heading"]))
        elements.append(Paragraph(
            f"Analiz sonuçlarına göre genel risk seviyesi {risk.lower()} olarak belirlenmiştir. "
            f"Çok yüksek risk katmanları %{very_high:.1f}, yüksek risk katmanları %{high:.1f} oranındadır. "
            f"Dominant kar tipleri: {', '.join(dominant[:3]) if dominant else 'Tespit edilmemiştir'}.",
            styles["body"]
        ))
        
        # Öneriler
        elements.append(Paragraph("OPERASYONEL ÖNERİLER", styles["heading"]))
        
        if risk == "ÇOK YÜKSEK":
            recommendations = (
                "Kritik risk seviyesi nedeniyle tüm faaliyetler askıya alınmalıdır. "
                "Sürekli izleme yapılmalı, meteorolojik koşullar yakından takip edilmelidir. "
                "Acil durum protokolleri aktif olmalıdır."
            )
        elif risk == "YÜKSEK":
            recommendations = (
                "Dikkatli hareket edilmeli, gereksiz riskler alınmamalıdır. "
                "Düzenli kontroller yapılmalı, zayıf tabakalar izlenmelidir. "
                "Güvenlik ekipmanları tam donanımlı olmalıdır."
            )
        elif risk == "ORTA":
            recommendations = (
                "Normal operasyonlar sürdürülebilir ancak dikkatli olunmalıdır. "
                "Günlük izleme yapılmalı, risk değerlendirmeleri güncel tutulmalıdır."
            )
        else:
            recommendations = (
                "Mevcut koşullar güvenlidir. Rutin kontroller yeterlidir. "
                "Mevsimsel değişiklikler izlenmelidir."
            )
        
        elements.append(Paragraph(recommendations, styles["body"]))
        
        # Sonuç
        elements.append(Paragraph("SONUÇ VE GELECEK GÖRÜNÜMÜ", styles["heading"]))
        elements.append(Paragraph(
            f"Bu rapor, {analysis_data.get('date_range', '')} tarih aralığı için "
            f"detaylı kar örtüsü analizi sunmaktadır. Snowpack simülasyonu ve AI destekli "
            f"analiz yöntemleri kullanılarak oluşturulmuştur. Sonuçlar, bölgesel koşullar "
            f"ve meteorolojik faktörler dikkate alınarak değerlendirilmiştir.",
            styles["body"]
        ))
        
        return elements