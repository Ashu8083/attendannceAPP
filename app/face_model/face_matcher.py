import logging
from typing import Tuple

import numpy as np

from app.exceptions.custom_exception import FaceDoseNotMatch, FaceNotFound

logger = logging.getLogger(__name__)


def arcface_match(
    stored_embedding: list[float] | None,
    live_embedding: list[float] | None,
) -> Tuple[float, float]:
    """
    Compare two face embeddings using cosine similarity.

    Returns:
      similarity: cosine similarity (-1.0 to 1.0)
      confidence: human readable percentage (0-100)
    """
    if stored_embedding is None or live_embedding is None:
        raise FaceNotFound()

    a = np.asarray(stored_embedding, dtype=np.float32)
    b = np.asarray(live_embedding, dtype=np.float32)

    if a.ndim != 1 or b.ndim != 1 or a.shape != b.shape or a.size == 0:
        logger.warning("Incompatible embedding shapes: stored=%s live=%s", a.shape, b.shape)
        raise FaceDoseNotMatch()

    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    if norm_a == 0.0 or norm_b == 0.0:
        raise FaceDoseNotMatch()

    similarity = float(np.dot(a, b) / (norm_a * norm_b))
    similarity = max(-1.0, min(1.0, similarity))
    confidence = (similarity + 1.0) * 50.0
    return round(similarity, 4), round(confidence, 2)
