"""
In-memory cache for uploaded document images keyed by session.

Avoids reading from disk on every slider movement; the pipeline reads the
cached ndarray for the current session.
"""
from typing import Dict, Optional

import numpy as np

_session_image_cache: Dict[str, np.ndarray] = {}


def get_cached_image(session_key: Optional[str]) -> Optional[np.ndarray]:
    """Returns the cached original image for the session, or None."""
    if not session_key:
        return None
    return _session_image_cache.get(session_key)


def set_cached_image(session_key: Optional[str], image: np.ndarray) -> None:
    """Stores the original image for the session. Overwrites any previous upload."""
    if session_key:
        _session_image_cache[session_key] = image.copy()
