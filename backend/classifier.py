"""Optional local computer-vision classifier interface (advisory only)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

logger = logging.getLogger("airavat.classifier")


@dataclass(slots=True)
class ClassificationResult:
    label: str
    confidence: float
    elephant_detected: bool
    model_version: str
    latency_ms: float
    advisory_only: bool = True
    error: str | None = None


class ElephantClassifier(Protocol):
    def classify(self, image_path: str | Path) -> ClassificationResult: ...


class DisabledClassifier:
    """Default no-op classifier preserving human-in-the-loop verification."""

    def classify(self, image_path: str | Path) -> ClassificationResult:
        return ClassificationResult(
            label="disabled",
            confidence=0.0,
            elephant_detected=False,
            model_version="none",
            latency_ms=0.0,
            advisory_only=True,
        )


class TorchvisionElephantClassifier:
    """Optional local torchvision SSDLite MobileNetV3 detector (COCO class 22 = elephant).

    Output is strictly advisory until independently validated on lawful regional day/night imagery.
    Never downloads weights automatically unless local model_path is provided or cached.
    """

    COCO_ELEPHANT_CLASS_ID = 22

    def __init__(self, model_path: str = "", confidence_threshold: float = 0.65) -> None:
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model_version = "ssdlite320_mobilenet_v3_large-unvalidated"
        self._model = None
        self._load_error: str | None = None

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        try:
            import torch
            from torchvision.models.detection import ssdlite320_mobilenet_v3_large

            model = ssdlite320_mobilenet_v3_large(weights=None)
            if self.model_path and Path(self.model_path).is_file():
                state = torch.load(self.model_path, map_location="cpu", weights_only=True)
                model.load_state_dict(state)
            else:
                self._load_error = "local_weights_missing"
                return False
            model.eval()
            self._model = model
            return True
        except Exception as exc:  # noqa: BLE001
            self._load_error = str(exc)
            logger.warning("Classifier unavailable: %s", exc)
            return False

    def classify(self, image_path: str | Path) -> ClassificationResult:
        t0 = time.perf_counter()
        if not self._ensure_loaded():
            return ClassificationResult(
                label="unavailable",
                confidence=0.0,
                elephant_detected=False,
                model_version=self.model_version,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                advisory_only=True,
                error=self._load_error,
            )
        try:
            import torch
            from PIL import Image
            from torchvision.transforms.functional import to_tensor

            with Image.open(image_path) as img:
                rgb = img.convert("RGB")
                tensor = to_tensor(rgb)

            with torch.no_grad():
                outputs = self._model([tensor])[0]  # type: ignore[misc]

            best_conf = 0.0
            for label_id, score in zip(outputs["labels"].tolist(), outputs["scores"].tolist()):
                if int(label_id) == self.COCO_ELEPHANT_CLASS_ID and float(score) > best_conf:
                    best_conf = float(score)

            detected = best_conf >= self.confidence_threshold
            return ClassificationResult(
                label="elephant" if detected else "other_or_empty",
                confidence=round(best_conf, 4),
                elephant_detected=detected,
                model_version=self.model_version,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                advisory_only=True,
            )
        except Exception as exc:  # noqa: BLE001
            return ClassificationResult(
                label="error",
                confidence=0.0,
                elephant_detected=False,
                model_version=self.model_version,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                advisory_only=True,
                error=str(exc),
            )
