import logging
import threading

import cv2
import numpy as np
from insightface.app import FaceAnalysis

from app.exceptions.custom_exception import FaceDetectionNotFound

logger = logging.getLogger(__name__)

_app = None
_lock = threading.Lock()


def _load_model() -> FaceAnalysis:
    global _app
    if _app is not None:
        return _app

    with _lock:
        if _app is not None:
            return _app

        logger.info("Loading InsightFace model (buffalo_l)...")
        model = FaceAnalysis(
            name="buffalo_l",
            providers=["CPUExecutionProvider"],
        )
        model.prepare(ctx_id=-1, det_size=(640, 640))
        _app = model
        logger.info("InsightFace model loaded successfully")

    return _app


def _extract_largest_face_embedding(image: np.ndarray) -> list[float]:
    max_dim = 960
    height, width = image.shape[:2]
    if max(height, width) > max_dim:
        scale = max_dim / float(max(height, width))
        image = cv2.resize(
            image,
            (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
            interpolation=cv2.INTER_AREA,
        )

    model = _load_model()
    faces = model.get(image)
    if not faces:
        raise FaceDetectionNotFound()

    face = max(
        faces,
        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]),
    )
    embedding = np.array(face.embedding, dtype=np.float32, copy=True)
    norm = float(np.linalg.norm(embedding))
    if norm == 0.0:
        raise FaceDetectionNotFound()

    embedding /= norm
    return embedding.tolist()


def extract_face_embedding(image_path: str) -> list[float]:
    """Return a 512-D L2-normalized embedding from an image file path."""
    img = cv2.imread(image_path)
    if img is None:
        logger.error("Cannot read image: %s", image_path)
        raise FaceDetectionNotFound()
    return _extract_largest_face_embedding(img)


def extract_face_embedding_db(image_bytes: bytes) -> list[float]:
    """Return a 512-D L2-normalized embedding from uploaded image bytes."""
    image = cv2.imdecode(
        np.frombuffer(image_bytes, np.uint8),
        cv2.IMREAD_COLOR,
    )
    if image is None:
        raise FaceDetectionNotFound()
    return _extract_largest_face_embedding(image)
