"""
🧠 MULTI-AGENT ORCHESTRATOR
Tüm agentları koordine eden merkezi sistem
"""

import logging
from pathlib import Path
from typing import Dict

from .image_agent import ImageProcessingAgent
from .analysis_agent import AnalysisAgent
from .report_agent import ReportAgent
from .pdf_agent import PDFGenerationAgent

logger = logging.getLogger(__name__)


class MultiAgentOrchestrator:
    """4 AI Agent'ı koordine eden orkestratör"""
    
    def __init__(self, groq_api_key: str, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Agentları başlat
        self.image_agent = ImageProcessingAgent(output_dir)
        self.analysis_agent = AnalysisAgent()
        self.report_agent = ReportAgent(groq_api_key)
        self.pdf_agent = PDFGenerationAgent(output_dir)
        
        logger.info("🧠 Multi-Agent Orchestrator initialized")
        logger.info(f"   📂 Output: {output_dir}")
    
    def generate_full_report(
            self,
            screenshot_path: str,
            pro_file_path: str,
            station_name: str,
            start_date: str,
            end_date: str,
            risk_chart_path: str = None,      # ← YENİ: Risk grafiği PNG
            risk_data: list = None,           # ← YENİ: Risk verisi
            risk_summary: Dict = None,        # ← YENİ: Risk özeti
            slope: float = 0,                 # ← YENİ: Eğim
            aspect_name: str = "Bilinmiyor"   # ← YENİ: Yamaç yönü
        ) -> Dict:
            """
            Tam akademik rapor oluştur (4 agent sırayla çalışır) + RİSK ANALİZİ
            
            Workflow:
            1. Image Agent: Screenshot'u Timeline/Profile'a ayır
            2. Analysis Agent: PNG + PRO analizi yap
            3. Report Agent: Groq ile Türkçe rapor yaz
            🆕 4. Risk Chart: Risk analizi grafiği ekle (opsiyonel)
            5. PDF Agent: 7-8 sayfalık PDF oluştur (risk grafiği dahil)
            
            Returns:
                {
                    "success": True,
                    "pdf_path": "/path/to/report.pdf",
                    "pdf_filename": "report_xxx.pdf",
                    "analysis": {...},
                    "agents_used": ["ImageAgent", "AnalysisAgent", "ReportAgent", "PDFAgent"],
                    "risk_included": True  # ← YENİ
                }
            """
            logger.info("\n" + "=" * 70)
            logger.info("🚀 MULTI-AGENT REPORT SYSTEM STARTING")
            logger.info("=" * 70)
            logger.info(f"📍 Station: {station_name}")
            logger.info(f"📅 Period: {start_date} → {end_date}")
            logger.info(f"📸 Screenshot: {Path(screenshot_path).name}")
            logger.info(f"📄 PRO File: {Path(pro_file_path).name}")
            
            # ← YENİ: Risk analizi var mı kontrol et
            if risk_chart_path:
                logger.info(f"⚠️ Risk Analysis: ENABLED")
                logger.info(f"📊 Risk Chart: {Path(risk_chart_path).name}")
                logger.info(f"📐 Slope: {slope}°")
                logger.info(f"🧭 Aspect: {aspect_name}")
            else:
                logger.info(f"⚠️ Risk Analysis: DISABLED")
            
            logger.info("=" * 70 + "\n")
            
            try:
                # ============ AGENT 1: IMAGE PROCESSING ============
                logger.info("🎬 AGENT 1: Image Processing")
                logger.info("-" * 70)
                
                image_result = self.image_agent.process_screenshot(
                    screenshot_path,
                    station_name
                )
                
                timeline_img = image_result["timeline"]
                profile_img = image_result["profile"]
                
                logger.info(f"✅ Timeline: {Path(timeline_img).name}")
                logger.info(f"✅ Profile: {Path(profile_img).name}")
                logger.info(f"✅ Resolution: {image_result['resolution']} @ {image_result['dpi']} DPI\n")
                
                # ============ AGENT 2: ANALYSIS ============
                logger.info("🎬 AGENT 2: Analysis")
                logger.info("-" * 70)
                
                analysis_data = self.analysis_agent.analyze_images(
                    timeline_img,
                    profile_img,
                    pro_file_path,
                    start_date,
                    end_date
                )
                
                logger.info(f"✅ Risk Level: {analysis_data['risk_level']}")
                logger.info(f"✅ Very High Risk: {analysis_data['very_high_risk_percentage']:.1f}%")
                logger.info(f"✅ High Risk: {analysis_data['high_risk_percentage']:.1f}%")
                logger.info(f"✅ Dominant Types: {', '.join(analysis_data['dominant_types'][:3])}\n")
                
                # ============ AGENT 3: REPORT WRITING ============
                logger.info("🎬 AGENT 3: Report Writing (Groq)")
                logger.info("-" * 70)
                
                main_report = self.report_agent.write_academic_report(
                    analysis_data,
                    station_name,
                    start_date,
                    end_date
                )
                
                logger.info(f"✅ Main report: {len(main_report)} characters")
                
                # Timeline analizi
                timeline_analysis = self.report_agent.generate_graph_analysis(
                    "timeline",
                    analysis_data
                )
                logger.info(f"✅ Timeline analysis: {len(timeline_analysis)} characters")
                
                # Profile analizi
                profile_analysis = self.report_agent.generate_graph_analysis(
                    "profile",
                    analysis_data
                )
                logger.info(f"✅ Profile analysis: {len(profile_analysis)} characters\n")
                
                # ============ 🆕 AGENT 3.5: RISK CHART (YENİ - OPSIYONEL) ============
                if risk_chart_path:
                    logger.info("🎬 AGENT 3.5: Risk Chart Processing")
                    logger.info("-" * 70)
                    logger.info(f"✅ Risk chart included: {Path(risk_chart_path).name}")
                    logger.info(f"✅ Risk summary: {len(risk_summary)} items" if risk_summary else "❌ No risk summary")
                    logger.info(f"✅ Slope: {slope}°, Aspect: {aspect_name}\n")
                
                # ============ AGENT 4: PDF GENERATION ============
                logger.info("🎬 AGENT 4: PDF Generation")
                logger.info("-" * 70)
                
                # PDF için görselleri kırp
                timeline_img = self.image_agent.crop_for_pdf(timeline_img, "timeline")
                profile_img = self.image_agent.crop_for_pdf(profile_img, "profile")
                
                # ← YENİ: Risk parametrelerini PDF agent'a gönder
                pdf_path = self.pdf_agent.create_academic_pdf(
                    main_report,
                    station_name,
                    timeline_img,
                    profile_img,
                    analysis_data,
                    timeline_analysis,
                    profile_analysis,
                    risk_chart_path=risk_chart_path,      # ← YENİ
                    risk_summary=risk_summary,            # ← YENİ
                    slope=slope,                          # ← YENİ
                    aspect_name=aspect_name               # ← YENİ
                )
                
                logger.info(f"✅ PDF created: {Path(pdf_path).name}")
                
                # ============ FINAL RESULT ============
                logger.info("\n" + "=" * 70)
                logger.info("✅ MULTI-AGENT REPORT SYSTEM COMPLETED")
                logger.info("=" * 70)
                logger.info(f"📄 PDF: {Path(pdf_path).name}")
                logger.info(f"⚠️ Risk: {analysis_data['risk_level']}")
                logger.info(f"🤖 Agents: 4/4 successful")
                
                # ← YENİ: Risk bilgisi ekle
                if risk_chart_path:
                    logger.info(f"📊 Risk Analysis: INCLUDED")
                    logger.info(f"📐 Slope: {slope}°, Aspect: {aspect_name}")
                
                logger.info("=" * 70 + "\n")
                
                return {
                    "success": True,
                    "pdf_path": pdf_path,
                    "pdf_filename": Path(pdf_path).name,
                    "timeline_image": timeline_img,
                    "profile_image": profile_img,
                    "analysis": analysis_data,
                    "agents_used": [
                        "ImageAgent",
                        "AnalysisAgent",
                        "ReportAgent",
                        "PDFAgent"
                    ],
                    "report_type": "Akademik Çığ Risk Değerlendirmesi",
                    "quality": "300 DPI - Professional",
                    "risk_included": risk_chart_path is not None,  # ← YENİ
                    "slope": slope,                                # ← YENİ
                    "aspect_name": aspect_name                     # ← YENİ
                }
                
            except Exception as e:
                logger.error(f"❌ ORCHESTRATOR ERROR: {e}")
                import traceback
                traceback.print_exc()
                raise Exception(f"Report generation failed: {e}")