"""
Ana Orchestrator - Tüm agent'ları koordine eder

Model Stratejisi:
  Agent 1 DataAnalyzer  → GPT-4o-mini (sayısal, hızlı)
  Agent 2 Meteorology   → GPT-4o (kısa yorum)
  Agent 3 Snowpack      → GPT-4o (teknik terminoloji)
  Agent 4 RiskAssessment→ GPT-4o (derin analiz)
"""

import logging
import os
from typing import Dict, List, Any

from langchain_openai import ChatOpenAI

from .data_preprocessor import DataPreprocessor
from .agents.data_analyzer import DataAnalyzerAgent
from .agents.meteorology import MeteorologyAgent
from .agents.snowpack import SnowpackAgent
from .agents.risk_assessment import RiskAssessmentAgent

logger = logging.getLogger(__name__)


class AvalancheReportOrchestrator:

    def __init__(
        self,
        groq_api_key: str = "",
        output_dir: str = "reports",
    ):
        logger.info("🧠 Initializing LangChain Orchestrator (OpenAI)...")

        openai_key = os.getenv("OPENAI_API_KEY", "")

        llm_fast = ChatOpenAI(
            model="gpt-4o-mini",
            api_key=openai_key,
            temperature=0.1,
            max_tokens=2048,
        )

        llm_quality = ChatOpenAI(
            model="gpt-4o",
            api_key=openai_key,
            temperature=0.1,
            max_tokens=4096,
        )

        llm_deep = ChatOpenAI(
            model="gpt-4o",
            api_key=openai_key,
            temperature=0.1,
            max_tokens=4096,
        )

        self.output_dir = output_dir
        self.preprocessor = DataPreprocessor()

        logger.info("🤖 Initializing agents with OpenAI models...")
        self.agents = {
            "data_analyzer":   DataAnalyzerAgent(llm_fast),
            "meteorology":     MeteorologyAgent(llm_quality),
            "snowpack":        SnowpackAgent(llm_quality),
            "risk_assessment": RiskAssessmentAgent(llm_deep),
        }

        logger.info("✅ Orchestrator ready")

    def generate_full_report(
        self,
        risk_data: List[Dict],
        pro_data: List[Dict],
        station_name: str,
        start_date: str,
        end_date: str,
        latitude: float,
        longitude: float,
        slope: float,
        aspect_name: str,
        risk_summary: Dict,
        agent_input: dict = None,
    ) -> Dict[str, Any]:

        try:
            logger.info("=" * 70)
            logger.info("🚀 LANGCHAIN MULTI-AGENT REPORT GENERATION STARTED")
            logger.info("=" * 70)

            logger.info("🔄 Preprocessing data...")

            enriched_context = self.preprocessor.prepare_enriched_context(
                risk_data=risk_data,
                pro_data=pro_data,
                risk_summary=risk_summary,
            )

            enriched_context['station_name'] = station_name
            enriched_context['start_date']   = start_date
            enriched_context['end_date']     = end_date
            enriched_context['latitude']     = latitude
            enriched_context['longitude']    = longitude
            enriched_context['slope']        = slope
            enriched_context['aspect_name']  = aspect_name

            logger.info(f"✅ Preprocessed: {enriched_context['statistics']}")

            total_tokens = 0
            agents_used  = []

            logger.info("\n🤖 AGENT 1: Data Analyzer [GPT-4o-mini]...")
            data_analysis = self.agents["data_analyzer"].analyze(enriched_context)
            agents_used.append("data_analyzer")
            total_tokens += data_analysis.get("token_usage", 0)
            logger.info(f"✅ Data Analyzer completed")
            enriched_context['data_analysis'] = data_analysis

            logger.info("\n🌡️ AGENT 2: Meteorology [GPT-4o]...")
            meteorology = self.agents["meteorology"].analyze(
                enriched_context,
                data_analysis=data_analysis,
            )
            agents_used.append("meteorology")
            total_tokens += meteorology.get("token_usage", 0)
            logger.info("✅ Meteorology Agent completed")
            enriched_context['meteorology'] = meteorology

            logger.info("\n❄️ AGENT 3: Snowpack [GPT-4o]...")
            snowpack = self.agents["snowpack"].analyze(
                enriched_context,
                data_analysis=data_analysis,
            )
            agents_used.append("snowpack")
            total_tokens += snowpack.get("token_usage", 0)
            logger.info("✅ Snowpack Agent completed")
            enriched_context['snowpack'] = snowpack

            logger.info("\n⚠️ AGENT 4: Risk Assessment [GPT-4o]...")
            risk_assessment = self.agents["risk_assessment"].analyze(
                enriched_context,
                data_analysis=data_analysis,
                meteorology=meteorology,
                snowpack=snowpack,
            )
            agents_used.append("risk_assessment")
            total_tokens += risk_assessment.get("token_usage", 0)
            logger.info("✅ Risk Assessment Agent completed")

            results = {
                'data_analysis':   data_analysis,
                'meteorology':     meteorology,
                'snowpack':        snowpack,
                'risk_assessment': risk_assessment,
            }

            logger.info("=" * 70)
            logger.info("✅ ALL AGENTS COMPLETED")
            logger.info(f"📊 Total token usage: {total_tokens}")
            logger.info("=" * 70)

            return {
                'success':      True,
                'agent_results': results,
                'token_usage':  total_tokens,
                'agents_used':  agents_used,
            }

        except Exception as e:
            logger.error(f"❌ Orchestrator error: {e}")
            import traceback
            traceback.print_exc()
            raise