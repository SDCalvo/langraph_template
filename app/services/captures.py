import glob
import logging
import os
from typing import Optional


logger = logging.getLogger("app.services.captures")


def clear_captures_dir(directory: Optional[str] = None) -> None:
    """Delete common image files in the captures directory on startup.

    If no directory is provided, defaults to "captures" under the current
    working directory. Best-effort; logs and continues on errors.
    """
    target_dir = directory or os.path.join(os.getcwd(), "captures")
    if not os.path.isdir(target_dir):
        return

    patterns = ("*.jpg", "*.jpeg", "*.png", "*.gif", "*.bmp", "*.tiff")
    deleted = 0
    for pat in patterns:
        for path in glob.glob(os.path.join(target_dir, pat)):
            try:
                os.remove(path)
                deleted += 1
            except Exception as exc:  # pragma: no cover
                logger.warning("Failed to delete %s: %s", path, exc)

    if deleted:
        logger.info("Deleted %d file(s) from %s", deleted, target_dir)

