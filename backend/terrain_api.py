from fastapi import FastAPI, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
import rasterio
from rasterio.windows import Window
import os
import tempfile

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DEM_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "output_SRTMGL1.tif")

@app.get("/terrain")
def get_terrain(
    lat: float = Query(...),
    lon: float = Query(...),
    n: int = Query(128, ge=16, le=512),
):
    if not os.path.exists(DEM_PATH):
        return {"error": f"DEM dosyası bulunamadı: {DEM_PATH}"}

    with rasterio.open(DEM_PATH) as ds:
        row, col = ds.index(lon, lat)
        half = n // 2
        win = Window(col - half, row - half, n, n)
        win = win.intersection(Window(0, 0, ds.width, ds.height))
        arr = ds.read(1, window=win).astype(np.float32)

        nodata = ds.nodata
        if nodata is not None:
            arr[arr == nodata] = np.nan
        if np.isnan(arr).any():
            arr = np.nan_to_num(arr, nan=float(np.nanmean(arr)))

        return {
            "n": int(arr.shape[0]),
            "min": float(arr.min()),
            "max": float(arr.max()),
            "elevation": arr.tolist(),
        }


@app.post("/terrain-upload")
async def terrain_upload(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        with rasterio.open(tmp_path) as ds:
            arr = ds.read(1).astype(np.float32)
            nodata = ds.nodata
            if nodata is not None:
                arr[arr == nodata] = np.nan
            if np.isnan(arr).any():
                arr = np.nan_to_num(arr, nan=float(np.nanmean(arr)))

        os.unlink(tmp_path)

        from scipy.ndimage import zoom
        h, w = arr.shape
        n = 128
        arr_resized = zoom(arr, (n / h, n / w), order=1).astype(np.float32)

        return {
            "n": n,
            "min": float(arr_resized.min()),
            "max": float(arr_resized.max()),
            "elevation": arr_resized.tolist(),
        }
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8010)