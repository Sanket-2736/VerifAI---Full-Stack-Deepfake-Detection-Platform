import torch
import torch.nn as nn
from torchvision import transforms
from torchvision.models import EfficientNet_B4_Weights, efficientnet_b4


IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def build_preprocessing_transform() -> transforms.Compose:
    """Preprocessing pipeline for inference-ready image tensors."""
    return transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )


class SpatialAttention(nn.Module):
    """Spatial attention that learns a per-pixel importance map."""

    def __init__(self, in_channels: int):
        super().__init__()
        hidden_channels = max(in_channels // 4, 32)
        self.attention = nn.Sequential(
            nn.Conv2d(in_channels, hidden_channels, kernel_size=3, padding=1, bias=False),
            nn.ReLU(inplace=True),
            nn.Conv2d(hidden_channels, 1, kernel_size=1, bias=True),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        weights = self.attention(x)
        return x * weights


class DeepFakeDetector(nn.Module):
    """EfficientNet-B4 backbone + spatial attention + custom classifier head."""

    def __init__(self, pretrained: bool = True, dropout: float = 0.4):
        super().__init__()
        weights = EfficientNet_B4_Weights.DEFAULT if pretrained else None
        backbone = efficientnet_b4(weights=weights)

        self.features = backbone.features
        self.spatial_attention = SpatialAttention(in_channels=1792)
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.classifier = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(1792, 256),
            nn.ReLU(inplace=True),
            nn.Linear(256, 64),
            nn.ReLU(inplace=True),
            nn.Linear(64, 2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feature_maps = self.features(x)
        attended = self.spatial_attention(feature_maps)
        pooled = self.pool(attended).flatten(1)
        return self.classifier(pooled)

