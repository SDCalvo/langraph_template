import logging
import os
import shlex
import shutil
import subprocess
from typing import List, Callable, TypeVar, Any


logger = logging.getLogger("app.services.camera_setup")

# Camera defaults (code-only; no environment required)
DEFAULT_DEVICE = "/dev/video0"
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 30
DEFAULT_PIXFMT = "MJPG"  # 1080p MJPG that previously looked best

# Exposure controls
# 1 = Manual, 3 = Aperture Priority (auto). Use manual to avoid overexposure.
AUTO_EXPOSURE_MODE = 1
# Stable baseline exposure; tune if needed (lower = darker)
EXPOSURE_ABSOLUTE = 150
# Avoid dynamic FPS ramping that can blow out exposure
EXPOSURE_DYNAMIC_FRAMERATE = 0  # best-effort; ignored if unsupported
POWER_LINE_FREQUENCY = 2  # 2=60Hz, 1=50Hz (best-effort)

# Auto white balance on by default
AUTO_WHITE_BALANCE = 1  # 1=auto, 0=manual
# Optional manual WB temperature used only if AUTO_WHITE_BALANCE == 0
WHITE_BALANCE_TEMPERATURE = 5000

# Picture controls (best-effort sane defaults)
DEFAULT_GAIN = 0
DEFAULT_CONTRAST = 32
DEFAULT_SATURATION = 64
DEFAULT_SHARPNESS = 3
DEFAULT_BACKLIGHT_COMP = 0
FOCUS_AUTO_CONTINUOUS = 1  # best-effort; if unsupported, we'll ignore
FOCUS_ABSOLUTE = 150       # fallback if auto not supported


def _run(cmd: List[str]) -> None:
    try:
        logger.info("Running: %s", " ".join(shlex.quote(c) for c in cmd))
        res = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if res.returncode != 0:
            logger.warning("Command failed (%s): %s\nstdout: %s\nstderr: %s", res.returncode, cmd, res.stdout.strip(), res.stderr.strip())
        else:
            if res.stdout.strip():
                logger.debug("stdout: %s", res.stdout.strip())
            if res.stderr.strip():
                logger.debug("stderr: %s", res.stderr.strip())
    except Exception as exc:  # pragma: no cover
        logger.exception("Error running command %s: %s", cmd, exc)


T = TypeVar("T")


def _get_env(key: str, default: T, cast: Callable[[str], T] | None = None) -> T:
    """Fetch an env var with optional casting and sensible fallbacks.

    - If the env var is missing/empty, returns default
    - If cast is provided, attempts to cast; on failure logs and returns default
    - If no cast is provided, returns the raw string value
    """
    raw = os.getenv(key)
    if raw is None or raw == "":
        return default
    if cast is None:
        # type: ignore[return-value]
        return raw  # returning as type T by convention of provided default
    try:
        return cast(raw)
    except Exception:
        logger.warning("Invalid value for %s=%r; using default %r", key, raw, default)
        return default


def apply_camera_settings() -> None:
    """Apply v4l2 camera defaults at server startup.

    Uses fixed defaults defined at the top of this module to keep configuration
    in code. All operations are best-effort and skipped if unsupported.
    """

    if shutil.which("v4l2-ctl") is None:
        logger.warning("v4l2-ctl not found on PATH; skipping camera setup")
        return

    dev = DEFAULT_DEVICE
    width = DEFAULT_WIDTH
    height = DEFAULT_HEIGHT
    fps = DEFAULT_FPS
    pixfmt = DEFAULT_PIXFMT

    exposure_mode = AUTO_EXPOSURE_MODE
    wb_auto = AUTO_WHITE_BALANCE
    wb_temp = WHITE_BALANCE_TEMPERATURE
    gain = DEFAULT_GAIN
    contrast = DEFAULT_CONTRAST
    saturation = DEFAULT_SATURATION
    sharpness = DEFAULT_SHARPNESS
    backlight = DEFAULT_BACKLIGHT_COMP

    # Format and FPS
    _run(["v4l2-ctl", "-d", dev, f"--set-fmt-video=width={width},height={height},pixelformat={pixfmt}"])
    _run(["v4l2-ctl", "-d", dev, f"--set-parm={fps}"])

    # Exposure
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=auto_exposure={exposure_mode}"])
    if exposure_mode == 1:
        _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=exposure_time_absolute={EXPOSURE_ABSOLUTE}"])
    # Best-effort: disable dynamic framerate and set mains frequency
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=exposure_dynamic_framerate={EXPOSURE_DYNAMIC_FRAMERATE}"])
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=power_line_frequency={POWER_LINE_FREQUENCY}"])

    # White balance
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=white_balance_automatic={wb_auto}"])
    if wb_auto == 0:
        _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=white_balance_temperature={wb_temp}"])

    # Picture controls (best-effort)
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=gain={gain},contrast={contrast},saturation={saturation},sharpness={sharpness},backlight_compensation={backlight}"])

    # Focus (try auto-continuous, else set a reasonable fixed focus)
    _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=focus_automatic_continuous={FOCUS_AUTO_CONTINUOUS}"])
    if FOCUS_AUTO_CONTINUOUS == 0:
        _run(["v4l2-ctl", "-d", dev, f"--set-ctrl=focus_absolute={FOCUS_ABSOLUTE}"])

    logger.info("Camera settings applied on %s (%dx%d %s @ %sfps, AE=%s, AWB=%s)", dev, width, height, pixfmt, fps, exposure_mode, wb_auto)


