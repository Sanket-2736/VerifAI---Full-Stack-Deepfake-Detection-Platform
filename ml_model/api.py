from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile

from inference import DeepFakeInferencePipeline


app = FastAPI(title="VerifAI ML Inference API", version="0.1.0")
pipeline = DeepFakeInferencePipeline(
    threshold=float(os.getenv("DETECTION_THRESHOLD", "0.5"))
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "ml_model", "mode": "inference"}


async def _save_upload(upload: UploadFile, suffix: str) -> Path:
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        data = await upload.read()
        tmp.write(data)
        return Path(tmp.name)


@app.post("/analyze/image")
async def analyze_image(file: UploadFile = File(...)) -> dict:
    suffix = Path(file.filename or "upload.jpg").suffix or ".jpg"
    tmp_path = await _save_upload(file, suffix)

    try:
        analysis = pipeline.analyze_image(tmp_path)
        return {"faces_detected": len(analysis), "results": analysis}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Image analysis failed: {exc}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/analyze/video")
async def analyze_video(file: UploadFile = File(...), sample_rate: int = 10) -> dict:
    if sample_rate <= 0:
        raise HTTPException(status_code=422, detail="sample_rate must be > 0")

    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    tmp_path = await _save_upload(file, suffix)

    try:
        return pipeline.analyze_video(tmp_path, sample_rate=sample_rate)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Video analysis failed: {exc}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/analyze/explain")
async def analyze_explain(
    image_path: str = Query(..., description="Absolute or container path to an image file"),
    face_index: int = Query(0, ge=0),
) -> dict:
    try:
        return pipeline.analyze_with_explanation(image_path, face_index=face_index)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Explainability failed: {exc}") from exc

