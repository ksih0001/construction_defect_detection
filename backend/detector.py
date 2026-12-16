"""Image validation, candidate screening and annotation.

The repository ships a single-class YOLO crack detector. The front-end knows
three classes, so the backend supports three explicit modes:

    rules   colour / contrast heuristics for all three classes
    yolo    YOLO only (cracks, with the committed weights)
    hybrid  YOLO cracks + heuristics for spalling and corrosion  (default)

``auto`` picks ``hybrid`` when usable weights and Ultralytics are available,
and falls back to ``rules`` otherwise. Every finding carries a ``source``
field (``model`` or ``rules``) so a model probability is never confused with
a heuristic score.
"""
from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

from config import detect_mode, model_path

LABELS = ("Crack", "Spalling", "Corrosion")
COLORS = {"Crack": "#0072db", "Spalling": "#d34d18", "Corrosion": "#8b3cc4"}
MAX_PIXELS = 32_000_000
CONFIDENCE = 0.25
MAX_DETECTIONS = 100

# Names used by public crack datasets and community weights.
ALIASES = {
    "crack": "Crack", "cracks": "Crack", "cracked": "Crack",
    "spall": "Spalling", "spalling": "Spalling",
    "corrosion": "Corrosion", "rust": "Corrosion", "rusts": "Corrosion",
    "rebar_corrosion": "Corrosion",
}


def decode(raw):
    """Decode, EXIF-normalise and flatten a JPEG/PNG upload."""
    with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as source:
        if source.width * source.height > MAX_PIXELS or getattr(source, "is_animated", False):
            raise ValueError("unsupported")
        source.load()
        img = ImageOps.exif_transpose(source)
        if img.has_transparency_data:
            rgba = img.convert("RGBA")
            background = Image.new("RGB", img.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        return img.convert("RGB")


def regions(mask, threshold, cell=10):
    """Group neighbouring grid cells with enough candidate pixels."""
    h, w = mask.shape
    padded = np.pad(mask, ((0, -h % cell), (0, -w % cell)))
    counts = padded.reshape(padded.shape[0] // cell, cell, -1, cell).sum(axis=(1, 3))
    active = set(zip(*np.nonzero(counts >= threshold)))
    while active:
        stack = [active.pop()]
        points = []
        while stack:
            i, j = stack.pop()
            points.append((i, j))
            for y in range(i - 1, i + 2):
                for x in range(j - 1, j + 2):
                    if (y, x) in active:
                        active.remove((y, x))
                        stack.append((y, x))
        rows, cols = zip(*points)
        x1, y1 = int(min(cols)) * cell, int(min(rows)) * cell
        x2, y2 = min(w, int(max(cols) + 1) * cell), min(h, int(max(rows) + 1) * cell)
        yield (x1, y1, x2, y2), len(points)


def rule_candidates(img, labels=LABELS):
    """Colour/contrast baseline. Scores are rule matches, not probabilities."""
    r, g, b = np.asarray(img, dtype=np.int16).transpose(2, 0, 1)
    gray = img.convert("L")
    a = np.asarray(gray, dtype=np.int16)
    closed = gray.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    relief = np.asarray(closed, dtype=np.int16) - a
    background = np.asarray(gray.filter(ImageFilter.GaussianBlur(28)), dtype=np.int16)
    rust = (r > 72) & (r - g > 27) & (g - b > 8) & (r - b > 50)
    shadow = (a < np.median(a) - 30) & (background - a > 13) & ~rust
    line = (relief > 28) & ~rust & (a < 160)

    recipes = [
        ("Corrosion", rust, 22, 5),
        ("Spalling", shadow, 50, 10),
        ("Crack", line, 10, 5),
    ]
    boxes = []
    for label, mask, threshold, minimum in recipes:
        if label not in labels:
            continue
        for box, count in regions(mask, threshold):
            x1, y1, x2, y2 = box
            width, height = x2 - x1, y2 - y1
            if count < minimum or width * height > a.size * 0.92:
                continue
            if label == "Spalling":
                if min(width, height) < 28 or a[y1:y2, x1:x2].std() < 15:
                    continue
            if label == "Crack":
                if max(width, height) < 50 or count * 10 > 3.8 * (width + height):
                    continue
                if any(
                    max(0, min(x2, X) - max(x1, x)) * max(0, min(y2, Y) - max(y1, y))
                    > 0.5 * width * height
                    for _, _, (x, y, X, Y) in boxes
                ):
                    continue
            score = min(0.99, 0.28 + 0.13 * math.log1p(count))
            boxes.append((label, score, box))

    merged = []
    for label, score, rect in sorted(boxes, key=lambda item: -item[1]):
        x, y, X, Y = rect
        for index, (other, strength, (u, v, U, V)) in enumerate(merged):
            if label == other and max(x - U, u - X, y - V, v - Y) <= 10:
                merged[index] = (label, strength,
                                 (min(x, u), min(y, v), max(X, U), max(Y, V)))
                break
        else:
            merged.append((label, score, rect))
    return merged[:12]


def unletterbox(mask, shape):
    """Undo YOLO's letterbox: crop the padding off a model-size mask (0..1 floats)."""
    mh, mw = mask.shape
    h, w = shape
    gain = min(mh / h, mw / w)
    pad_x, pad_y = (mw - w * gain) / 2, (mh - h * gain) / 2
    top, left = int(round(pad_y - 0.1)), int(round(pad_x - 0.1))
    bottom, right = mh - int(round(pad_y + 0.1)), mw - int(round(pad_x + 0.1))
    return mask[top:bottom, left:right]


class Detector:
    def __init__(self, weights=None, mode=None):
        requested = (mode if mode is not None else detect_mode()).strip().lower()
        if requested not in ("auto", "rules", "yolo", "hybrid"):
            raise ValueError(f"unknown detection mode: {requested}")
        self.requested = requested
        self._model_path = Path(weights) if weights is not None else model_path()
        self.model = None
        self.classes = {}

        if requested in ("auto", "yolo", "hybrid") and self._model_path.is_file():
            try:
                from ultralytics import YOLO

                model = YOLO(str(self._model_path))
                names = {
                    int(key): ALIASES.get(str(value).strip().lower())
                    for key, value in model.names.items()
                }
                if not any(names.values()):
                    raise ValueError("no supported defect classes in model")
                self.model, self.classes = model, names
            except Exception:
                # Missing dependency or incompatible weight: auto/rules still work.
                self.model, self.classes = None, {}

        if requested == "yolo" and self.model is None:
            raise RuntimeError(
                f"YOLO mode needs usable weights at {self._model_path} and ultralytics"
            )

        if requested == "auto":
            if not self.model:
                self.mode = "rules"
            elif set(LABELS) <= set(self.classes.values()):
                self.mode = "yolo"  # the model covers every class; no rules needed
            else:
                self.mode = "hybrid"
        elif requested == "rules":
            self.mode = "rules"
        else:
            self.mode = requested

        if self.mode == "yolo":
            self.rule_labels = ()
        elif self.mode == "hybrid":
            self.rule_labels = tuple(l for l in LABELS if l not in self.classes.values())
        else:
            self.rule_labels = LABELS

    def describe(self):
        return {
            "mode": self.mode,
            "model": str(self._model_path) if self.model else None,
            "classes": sorted({name for name in self.classes.values() if name}),
            "rule_classes": list(self.rule_labels),
        }

    def _predict(self, image, view):
        if self.model is None:
            return []
        result = self.model.predict(
            source=image, conf=CONFIDENCE, max_det=MAX_DETECTIONS, verbose=False
        )[0]
        scale_x, scale_y = view.width / image.width, view.height / image.height
        # Segmentation weights (e.g. YOLO26n-seg) also return a pixel mask per box.
        masks = [None] * len(result.boxes)
        if getattr(result, "masks", None) is not None:
            data = result.masks.data.cpu().numpy()
            masks = [unletterbox(m, result.orig_shape) for m in data]
        found = []
        for box, mask in zip(result.boxes, masks):
            label = self.classes.get(int(box.cls.item()))
            if not label:
                continue
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            if mask is not None:
                mask = Image.fromarray((mask > 0.5).astype(np.uint8) * 255).resize(view.size)
            found.append({
                "label": label,
                "score": float(box.conf.item()),
                "box": (x1 * scale_x, y1 * scale_y, x2 * scale_x, y2 * scale_y),
                "mask": mask,
                "source": "model",
            })
        return found

    def analyze(self, raw):
        """Return (status, width, height, findings, annotated preview JPEG)."""
        try:
            image = decode(raw)
        except (OSError, ValueError, Image.DecompressionBombError):
            return "invalid", 0, 0, [], None

        width, height = image.size
        if min(width, height) < 96:
            return "small", width, height, [], None

        view = image.copy()
        view.thumbnail((1000, 1000))
        gray = np.asarray(view.convert("L"), dtype=np.int16)
        laplace = (4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1]
                   - gray[1:-1, :-2] - gray[1:-1, 2:])
        # Smooth but sharp concrete (e.g. CUBIT tiles) scores ~5; a real out-of-focus photo ~2.
        status = "blur" if laplace.var() < 3 else "ok"

        candidates = []
        if status == "ok":
            candidates.extend(self._predict(image, view))
            if self.rule_labels:
                for label, score, box in rule_candidates(view, self.rule_labels):
                    candidates.append({"label": label, "score": score, "box": box,
                                       "source": "rules"})

        masked = [item for item in candidates if item.get("mask") is not None]
        if masked:
            # Semi-transparent colour over every segmented pixel.
            view = view.convert("RGBA")
            for item in masked:
                rgb = ImageColor.getrgb(COLORS[item["label"]])
                fill = Image.new("RGBA", view.size, rgb + (255,))
                view.paste(Image.blend(view, fill, 0.55), mask=item["mask"])
            view = view.convert("RGB")

        draw = ImageDraw.Draw(view)
        font = ImageFont.load_default(size=16)
        findings = []
        for number, item in enumerate(candidates, 1):
            label, score, (x1, y1, x2, y2) = item["label"], item["score"], item["box"]
            rect = [round(x1 * width / view.width), round(y1 * height / view.height),
                    round(x2 * width / view.width), round(y2 * height / view.height)]
            findings.append({"label": label, "score": round(score, 4), "box": rect,
                             "source": item["source"]})
            color = COLORS[label]
            draw.rectangle((x1, y1, x2, y2), outline=color, width=1 if item.get("mask") is not None else 3)
            tag = f"{number} {label}"
            tag_width = draw.textlength(tag, font=font) + 12
            left, top = max(0, min(x1, view.width - tag_width)), max(0, y1 - 24)
            draw.rectangle((left, top, left + tag_width, top + 24), fill=color)
            draw.text((left + 6, top + 3), tag, fill="white", font=font)

        output = io.BytesIO()
        view.save(output, "JPEG", quality=90)
        return status, width, height, findings, output.getvalue()
