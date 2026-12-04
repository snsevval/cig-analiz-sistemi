from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pathlib import Path
import os
from datetime import datetime
import logging

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI
app = FastAPI(title="MeteoSens Backend API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories
BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
REPORTS_DIR = BASE_DIR / "reports"

for folder in [INPUT_DIR, OUTPUT_DIR, REPORTS_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# ============================================================================
# ENDPOINTS
# ============================================================================

@app.get("/")
async def root():
    return {
        "message": "MeteoSens Backend API v1.0",
        "status": "active",
        "endpoints": ["/api/smet/upload", "/api/snowpack/run", "/api/snowpack/pro/{id}"]
    }

@app.post("/api/smet/upload")
async def upload_smet(file: UploadFile = File(...)):
    """SMET dosyasını yükle"""
    try:
        safe_filename = file.filename.replace(" ", "_")
        file_path = INPUT_DIR / safe_filename
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        smet_id = safe_filename.replace(".smet", "")
        
        logger.info(f"✅ SMET uploaded: {safe_filename}")
        
        return {
            "success": True,
            "smet_id": smet_id,
            "filename": safe_filename,
            "size": len(content)
        }
        
    except Exception as e:
        logger.error(f"❌ Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/snowpack/run")
async def run_snowpack(data: dict):
    """Snowpack simülasyonu çalıştır (MOCK)"""
    try:
        smet_id = data.get("smet_id")
        
        if not smet_id:
            raise HTTPException(status_code=400, detail="smet_id required")
        
        pro_content = generate_mock_pro_file(smet_id)
        
        pro_filename = f"{smet_id}_simulation.pro"
        pro_path = OUTPUT_DIR / pro_filename
        
        with open(pro_path, "w") as f:
            f.write(pro_content)
        
        logger.info(f"✅ PRO file created: {pro_filename}")
        
        return {
            "success": True,
            "simulation_id": smet_id,
            "pro_filename": pro_filename,
            "status": "completed"
        }
        
    except Exception as e:
        logger.error(f"❌ Snowpack error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/snowpack/pro/{simulation_id}")
async def get_pro_file(simulation_id: str):
    """PRO dosyasını indir"""
    try:
        pro_files = list(OUTPUT_DIR.glob(f"{simulation_id}*.pro"))
        
        if not pro_files:
            raise HTTPException(status_code=404, detail="PRO file not found")
        
        pro_path = pro_files[0]
        
        logger.info(f"📥 Serving PRO: {pro_path.name}")
        
        return FileResponse(
            path=pro_path,
            media_type="text/plain",
            filename=pro_path.name
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ PRO download error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def generate_mock_pro_file(station_id: str) -> str:
    """Mock .PRO dosyası oluştur"""
    lines = []
    for day in range(8):
        for hour in range(24):
            timestamp = f"2025-12-0{day+1} {hour:02d}:00:00"
            snow_height = min(100, 5 * (day * 24 + hour))
            temp = 273.15 - (day * 0.5) - (hour * 0.1)
            density = 100 + (day * 20)
            
            line = f"0500,{timestamp},{day*24+hour},{snow_height},{temp:.2f},{density},0,1.0,0.0,1.2"
            lines.append(line)
    
    return "\n".join(lines)

# ============================================================================
# RUN SERVER
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*70)
    print("🚀 MeteoSens Backend API Starting...")
    print("="*70)
    print("📖 Docs: http://127.0.0.1:8000/docs")
    print("🌐 Server: http://127.0.0.1:8000")
    print("="*70 + "\n")
    
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)