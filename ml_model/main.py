import os
import random

import torch
from fastapi import FastAPI
from pydantic import BaseModel


app = FastAPI(title="VerifAI ML Model", version="0.1.0")

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DETECTION_THRESHOLD = float(os.getenv("DETECTION_THRESHOLD", "0.5"))


class DetectionRequest(BaseModel):
    media_url: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "ml_model", "device": DEVICE}


@app.post("/predict")
async def predict(payload: DetectionRequest) -> dict:
    # Placeholder for a real PyTorch inference pipeline.
    score = random.random()
    return {
        "media_url": payload.media_url,
        "deepfake_score": score,
        "is_deepfake": score >= DETECTION_THRESHOLD,
        "threshold": DETECTION_THRESHOLD,
        "model": "placeholder-pytorch-detector",
    }
