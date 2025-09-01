import base64
import glob
import logging
import os
from datetime import datetime
from typing import Iterable, Literal, Tuple

import cv2


ImageMime = Literal["image/jpeg", "image/png"]


logger = logging.getLogger("app.services.webcam")

# Capture preferences
CAPTURE_WIDTH = 1920
CAPTURE_HEIGHT = 1080
WARMUP_FRAMES = 5


def _encode_image(frame, mime_type: ImageMime, jpeg_quality: int) -> Tuple[str, str]:
    if mime_type == "image/png":
        success, buffer = cv2.imencode(".png", frame)
    else:
        success, buffer = cv2.imencode(
            ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)]
        )
    if not success:
        raise RuntimeError("Failed to encode image")
    b64 = base64.b64encode(buffer).decode("ascii")
    return mime_type, b64


def _iter_candidate_indices() -> Iterable[int]:
    # Prefer explicit device nodes if present; else try small index range
    nodes = sorted(glob.glob("/dev/video*"))
    if nodes:
        for n in nodes:
            try:
                yield int(n.replace("/dev/video", ""))
            except Exception:
                continue
    for idx in range(0, 5):
        yield idx


def capture_image_base64(
    mime_type: ImageMime = "image/jpeg",
    jpeg_quality: int = 95,
) -> dict:
    logger.info("Probing for available webcam (cv2=%s)", getattr(cv2, "__version__", "unknown"))

    cap = None
    opened_index: int | None = None
    for idx in _iter_candidate_indices():
        try:
            cap = cv2.VideoCapture(idx)
            if cap.isOpened():
                opened_index = idx
                break
            cap.release()
        except Exception:
            try:
                if cap is not None:
                    cap.release()
            finally:
                cap = None

        # Try V4L2 explicitly if default failed
        try:
            cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
            if cap.isOpened():
                opened_index = idx
                break
            cap.release()
        except Exception:
            try:
                if cap is not None:
                    cap.release()
            finally:
                cap = None

    if opened_index is None or cap is None or not cap.isOpened():
        devices = sorted(glob.glob("/dev/video*"))
        logger.error("No working webcam found. Present devices: %s", ", ".join(devices) if devices else "(none)")
        raise RuntimeError("No working webcam found")

    logger.info("Using /dev/video%d", opened_index)

    # Hint desired resolution/fps to the backend (best-effort)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE_HEIGHT)
    except Exception:  # pragma: no cover
        pass

    # Warm-up frames so AE/AWB can settle
    ok, frame = False, None
    for _ in range(WARMUP_FRAMES):
        ok, frame = cap.read()
        if not ok:
            break
    # Log some properties for diagnostics
    try:
        width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = cap.get(cv2.CAP_PROP_FPS)
        logger.info("Capture properties: %.0fx%.0f @ %.2f FPS", width, height, fps)
    except Exception:  # pragma: no cover
        pass
    cap.release()

    if not ok or frame is None:
        logger.error("Failed to capture image from webcam (read returned ok=%s)", ok)
        raise RuntimeError("Failed to capture image from webcam")

    try:
        mime, b64 = _encode_image(frame, mime_type=mime_type, jpeg_quality=jpeg_quality)
        logger.info("Encoded frame as %s (size=%d chars b64)", mime, len(b64))

        # Save to disk for inspection
        ext = ".png" if mime == "image/png" else ".jpg"
        captures_dir = os.path.join(os.getcwd(), "captures")
        os.makedirs(captures_dir, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(captures_dir, f"capture_{ts}{ext}")
        with open(out_path, "wb") as f:
            f.write(base64.b64decode(b64))
        logger.info("Saved capture to %s", out_path)

        return {"mime_type": mime, "b64": b64, "path": out_path}
    except Exception as exc:
        logger.exception("Failed to encode image: %s", exc)
        raise


