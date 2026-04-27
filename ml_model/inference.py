from __future__ import annotations

from pathlib import Path

import cv2
import torch
from facenet_pytorch import MTCNN
from PIL import Image

from deepfake_detector import DeepFakeDetector, build_preprocessing_transform
from gradcam import GradCAM


class DeepFakeInferencePipeline:
    def __init__(self, model: DeepFakeDetector | None = None, threshold: float = 0.5):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = (model or DeepFakeDetector(pretrained=True)).to(self.device).eval()
        self.threshold = threshold
        self.preprocess = build_preprocessing_transform()
        self.mtcnn = MTCNN(keep_all=True, device=self.device)
        self.gradcam = GradCAM(self.model)

    @torch.inference_mode()
    def _predict_face(self, face_image: Image.Image) -> tuple[float, str, float]:
        face_tensor = self.preprocess(face_image).unsqueeze(0).to(self.device)
        logits = self.model(face_tensor)
        probs = torch.softmax(logits, dim=1)[0]
        fake_prob = float(probs[1].item())
        verdict = "fake" if fake_prob >= self.threshold else "real"
        confidence = fake_prob if verdict == "fake" else (1.0 - fake_prob)
        return fake_prob, verdict, float(confidence)

    def analyze_image(self, image_path: str | Path) -> list[dict]:
        image = Image.open(image_path).convert("RGB")
        boxes, _ = self.mtcnn.detect(image)

        if boxes is None:
            return []

        results: list[dict] = []
        width, height = image.size

        for box in boxes:
            x1, y1, x2, y2 = box.tolist()
            x1 = max(0, int(x1))
            y1 = max(0, int(y1))
            x2 = min(width, int(x2))
            y2 = min(height, int(y2))
            if x2 <= x1 or y2 <= y1:
                continue

            face_crop = image.crop((x1, y1, x2, y2))
            fake_prob, verdict, confidence = self._predict_face(face_crop)
            results.append(
                {
                    "face_location": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                    "image_width": width,
                    "image_height": height,
                    "fake_probability": fake_prob,
                    "verdict": verdict,
                    "confidence": confidence,
                }
            )

        return results

    def analyze_with_explanation(
        self, image_path: str | Path, face_index: int = 0
    ) -> dict:
        image = Image.open(image_path).convert("RGB")
        boxes, _ = self.mtcnn.detect(image)
        if boxes is None or len(boxes) == 0:
            raise ValueError("No face detected in provided image")

        width, height = image.size
        if face_index < 0 or face_index >= len(boxes):
            raise ValueError("face_index out of range")

        x1, y1, x2, y2 = boxes[face_index].tolist()
        x1 = max(0, int(x1))
        y1 = max(0, int(y1))
        x2 = min(width, int(x2))
        y2 = min(height, int(y2))
        if x2 <= x1 or y2 <= y1:
            raise ValueError("Invalid face crop bounds")

        face_crop = image.crop((x1, y1, x2, y2))
        face_tensor = self.preprocess(face_crop).unsqueeze(0).to(self.device)

        with torch.enable_grad():
            logits = self.model(face_tensor)
            probs = torch.softmax(logits, dim=1)[0]
            fake_prob = float(probs[1].item())
            verdict = "fake" if fake_prob >= self.threshold else "real"
            confidence = fake_prob if verdict == "fake" else (1.0 - fake_prob)
            target_class = int(torch.argmax(probs).item())
            heatmap = self.gradcam.generate_heatmap(face_tensor, target_class=target_class)

        blended = self.gradcam.blend_on_face(face_crop, heatmap, alpha=0.4)
        heatmap_base64 = self.gradcam.to_base64_png(blended)

        return {
            "verdict": {
                "face_location": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                "image_width": width,
                "image_height": height,
                "fake_probability": fake_prob,
                "verdict": verdict,
                "confidence": float(confidence),
            },
            "heatmap_png_base64": heatmap_base64,
        }

    def analyze_video(self, video_path: str | Path, sample_rate: int = 10) -> dict:
        if sample_rate <= 0:
            raise ValueError("sample_rate must be > 0")

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Unable to open video file")

        frame_index = 0
        sampled_frames = 0
        fake_frames = 0

        try:
            while True:
                success, frame_bgr = cap.read()
                if not success:
                    break

                if frame_index % sample_rate == 0:
                    sampled_frames += 1
                    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                    frame_image = Image.fromarray(frame_rgb)
                    boxes, _ = self.mtcnn.detect(frame_image)

                    if boxes is not None and len(boxes) > 0:
                        frame_fake_probs: list[float] = []
                        frame_width, frame_height = frame_image.size
                        for box in boxes:
                            x1, y1, x2, y2 = box.tolist()
                            x1 = max(0, int(x1))
                            y1 = max(0, int(y1))
                            x2 = min(frame_width, int(x2))
                            y2 = min(frame_height, int(y2))
                            if x2 <= x1 or y2 <= y1:
                                continue
                            face_crop = frame_image.crop((x1, y1, x2, y2))
                            fake_prob, _, _ = self._predict_face(face_crop)
                            frame_fake_probs.append(fake_prob)

                        if frame_fake_probs and max(frame_fake_probs) >= self.threshold:
                            fake_frames += 1

                frame_index += 1
        finally:
            cap.release()

        fake_frame_percentage = (
            (fake_frames / sampled_frames) * 100.0 if sampled_frames > 0 else 0.0
        )
        overall_verdict = "fake" if fake_frame_percentage >= 50.0 else "real"

        return {
            "total_frames_sampled": sampled_frames,
            "fake_frame_percentage": fake_frame_percentage,
            "overall_verdict": overall_verdict,
        }

