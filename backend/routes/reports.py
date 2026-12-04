
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import pandas as pd
from datetime import datetime
import os
from pathlib import Path

router = APIRouter(prefix="/api/reports", tags=["reports"])

# Request model
class ReportGenerateRequest(BaseModel):
    location_id: str
    start_date: str  # "2024-02-01"
    end_date: str    # "2024-02-07"
    df_csv_path: str  # "debug_outputs/df_with_risk_v3_20260209_125525.csv"
    nivis_png_path: Optional[str] = None  # "output2/sim_1770630768_niviz.png"

# Response model
class ReportGenerateResponse(BaseModel):
    success: bool
    report_id: str
    pdf_url: str
    message: str

@router.post("/generate", response_model=ReportGenerateResponse)
async def generate_avalanche_report(request: ReportGenerateRequest):
    """
    Avalanche risk raporu oluştur
    """
    try:
        print(f"🔵 Report generation started for location: {request.location_id}")
        
        # 1. DataFrame'i yükle
        df_path = Path("backend") / request.df_csv_path
        if not df_path.exists():
            raise HTTPException(status_code=404, detail=f"DataFrame not found: {df_path}")
        
        df = pd.read_csv(df_path)
        print(f"✅ DataFrame loaded: {len(df)} rows")
        
        # 2. Tarih filtreleme
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        start_dt = pd.to_datetime(request.start_date)
        end_dt = pd.to_datetime(request.end_date)
        
        df_filtered = df[
            (df['timestamp'] >= start_dt) & 
            (df['timestamp'] <= end_dt)
        ].copy()
        
        print(f"✅ Filtered to date range: {len(df_filtered)} rows")
        
        if df_filtered.empty:
            raise HTTPException(status_code=400, detail="No data in selected date range")
        
        # 3. Risk period detection
        from services.report_generator import detect_risk_periods
        risk_periods = detect_risk_periods(df_filtered, threshold=50)
        
        print(f"✅ Detected {len(risk_periods)} risk periods")
        
        # 4. Report generation (placeholder for now)
        report_id = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # TODO: Actual report generation will be implemented in next steps
        
        return ReportGenerateResponse(
            success=True,
            report_id=report_id,
            pdf_url=f"/reports/{report_id}.pdf",
            message=f"Report generated successfully with {len(risk_periods)} risk periods"
        )
        
    except Exception as e:
        print(f"❌ Error generating report: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))