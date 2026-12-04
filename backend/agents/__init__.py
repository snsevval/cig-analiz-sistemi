"""
🤖 MULTI-AGENT SYSTEM FOR SNOWPACK REPORT GENERATION
MeteoSens - Academic Avalanche Risk Assessment
"""

from .image_agent import ImageProcessingAgent
from .analysis_agent import AnalysisAgent
from .report_agent import ReportAgent
from .pdf_agent import PDFGenerationAgent
from .orchestrator import MultiAgentOrchestrator

__all__ = [
    "ImageProcessingAgent",
    "AnalysisAgent",
    "ReportAgent",
    "PDFGenerationAgent",
    "MultiAgentOrchestrator"
]

__version__ = "1.0.0"