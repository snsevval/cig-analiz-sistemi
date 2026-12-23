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

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DEM_PATH = os.path.join(DATA_DIR, "output_SRTMGL1.tif")   # Bahçesaray çevresi (varsayılan)


def dem_for(lat: float, lon: float) -> str:
    """Noktayı kapsayan yükseklik dosyası (data/*.tif); bulunamazsa varsayılan."""
    import glob
    for path in sorted(glob.glob(os.path.join(DATA_DIR, "*.tif"))):
        try:
            with rasterio.open(path) as ds:
                b = ds.bounds
                if b.left <= lon <= b.right and b.bottom <= lat <= b.top:
                    return path
        except Exception:
            continue
    return DEM_PATH

def cell_size_m(ds, lat: float, scale_x: float = 1.0, scale_y: float = 1.0) -> float:
    """Hücre boyutu (m). Coğrafi koordinatta derece → metre çevrilir; iki yönün geometrik ortalaması."""
    rx, ry = abs(ds.res[0]) * scale_x, abs(ds.res[1]) * scale_y
    if ds.crs is None or ds.crs.is_geographic:
        rx *= 111320.0 * np.cos(np.radians(lat)); ry *= 111320.0
    return float(np.sqrt(rx * ry))


@app.get("/terrain")
def get_terrain(
    lat: float = Query(...),
    lon: float = Query(...),
    n: int = Query(128, ge=16, le=512),
):
    path = dem_for(lat, lon)
    if not os.path.exists(path):
        return {"error": f"DEM dosyası bulunamadı: {path}"}

    with rasterio.open(path) as ds:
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
            "cell_m": cell_size_m(ds, lat),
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
            h0, w0 = arr.shape
            try:
                center_lat = (ds.bounds.top + ds.bounds.bottom) / 2 if (ds.crs is None or ds.crs.is_geographic) else 0.0
                cell_m = cell_size_m(ds, center_lat, w0 / 128.0, h0 / 128.0)
            except Exception:
                cell_m = 30.0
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
            "cell_m": cell_m,
            "elevation": arr_resized.tolist(),
        }
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8010)