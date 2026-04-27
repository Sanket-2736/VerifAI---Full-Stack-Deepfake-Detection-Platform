from __future__ import annotations

import base64
from io import BytesIO

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from deepfake_detector import DeepFakeDetector


class GradCAM:
    def __init__(self, model: DeepFakeDetector):
        self.model = model
        self.activations: torch.Tensor | None = None
        self.gradients: torch.Tensor | None = None
        self.target_layer = self._find_last_conv_layer(self.model.features)
        self._register_hooks()

    def _find_last_conv_layer(self, module: torch.nn.Module) -> torch.nn.Module:
        last_conv = None
        for layer in module.modules():
            if isinstance(layer, torch.nn.Conv2d):
                last_conv = layer
        if last_conv is None:
            raise ValueError("No convolutional layer found for GradCAM hooks")
        return last_conv

    def _register_hooks(self) -> None:
        def forward_hook(_: torch.nn.Module, __, output: torch.Tensor) -> None:
            self.activations = output.detach()

        def backward_hook(_: torch.nn.Module, __, grad_output) -> None:
            self.gradients = grad_output[0].detach()

        self.target_layer.register_forward_hook(forward_hook)
        self.target_layer.register_full_backward_hook(backward_hook)

    def generate_heatmap(
        self, input_tensor: torch.Tensor, target_class: int | None = None
    ) -> np.ndarray:
        self.model.zero_grad(set_to_none=True)
        logits = self.model(input_tensor)
        class_idx = int(logits.argmax(dim=1).item()) if target_class is None else target_class
        score = logits[:, class_idx]
        score.backward(retain_graph=True)

        if self.activations is None or self.gradients is None:
            raise RuntimeError("GradCAM hooks did not capture activations/gradients")

        weights = self.gradients.mean(dim=(2, 3), keepdim=True)
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(
            cam, size=input_tensor.shape[2:], mode="bilinear", align_corners=False
        )
        cam = cam.squeeze().detach().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return cam

    def blend_on_face(
        self, face_image: Image.Image, heatmap: np.ndarray, alpha: float = 0.4
    ) -> np.ndarray:
        face_rgb = np.array(face_image.convert("RGB"))
        face_bgr = cv2.cvtColor(face_rgb, cv2.COLOR_RGB2BGR)
        heatmap_resized = cv2.resize(heatmap, (face_bgr.shape[1], face_bgr.shape[0]))
        heatmap_uint8 = np.uint8(255 * heatmap_resized)
        colored = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)
        blended_bgr = cv2.addWeighted(face_bgr, 1.0 - alpha, colored, alpha, 0)
        return cv2.cvtColor(blended_bgr, cv2.COLOR_BGR2RGB)

    @staticmethod
    def to_base64_png(image_rgb: np.ndarray) -> str:
        image = Image.fromarray(image_rgb)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")
