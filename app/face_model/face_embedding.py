import asyncio
import logging
import threading
import weakref

import cv2
import numpy as np
import onnxruntime
from insightface.app import FaceAnalysis

from app.core.config import settings
from app.exceptions.custom_exception import FaceDetectionNotFound

logger = logging.getLogger(__name__)

_app = None
_lock = threading.Lock()
_loop_semaphores: weakref.WeakKeyDictionary[
    asyncio.AbstractEventLoop, asyncio.Semaphore
] = weakref.WeakKeyDictionary()


def _build_onnx_session_options() -> onnxruntime.SessionOptions:
    """Create bounded ONNX Runtime thread options to avoid CPU thrashing under concurrency."""
    sess_options = onnxruntime.SessionOptions()
    sess_options.intra_op_num_threads = max(1, settings.FACE_ONNX_INTRA_THREADS)
    sess_options.inter_op_num_threads = max(1, settings.FACE_ONNX_INTER_THREADS)
    sess_options.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
    sess_options.graph_optimization_level = (
        onnxruntime.GraphOptimizationLevel.ORT_ENABLE_ALL
    )
    return sess_options


def _resolve_execution_providers() -> tuple[list[str], int]:
    """Select CUDA when explicitly enabled and available; otherwise stay on CPU."""
    if settings.FACE_USE_GPU:
        available = onnxruntime.get_available_providers()
        if "CUDAExecutionProvider" in available:
            return ["CUDAExecutionProvider", "CPUExecutionProvider"], 0
        logger.warning(
            "FACE_USE_GPU=True requested, but CUDAExecutionProvider is unavailable (%s); "
            "falling back to CPUExecutionProvider",
            available,
        )
    return ["CPUExecutionProvider"], -1


def get_inference_semaphore() -> asyncio.Semaphore:
    """Return a per-event-loop semaphore capping concurrent face inference calls."""
    loop = asyncio.get_running_loop()
    semaphore = _loop_semaphores.get(loop)
    if semaphore is None:
        semaphore = asyncio.Semaphore(max(1, settings.FACE_MAX_CONCURRENT_INFERENCES))
        _loop_semaphores[loop] = semaphore
    return semaphore


def _load_model() -> FaceAnalysis:
    global _app
    if _app is not None:
        return _app

    with _lock:
        if _app is not None:
            return _app

        allowed_modules = settings.face_allowed_modules_list
        providers, ctx_id = _resolve_execution_providers()
        det_size = max(128, settings.FACE_DET_SIZE)
        sess_options = _build_onnx_session_options()

        logger.info(
            "Loading InsightFace model (name=%s, modules=%s, det_size=%s, providers=%s)...",
            settings.FACE_MODEL_NAME,
            allowed_modules,
            det_size,
            providers,
        )
        model = FaceAnalysis(
            name=settings.FACE_MODEL_NAME,
            allowed_modules=allowed_modules,
            providers=providers,
            sess_options=sess_options,
        )
        model.prepare(ctx_id=ctx_id, det_size=(det_size, det_size))
        _app = model
        logger.info("InsightFace model loaded successfully")

    return _app


def warm_face_model() -> FaceAnalysis:
    """Pre-load InsightFace into memory at worker/server startup."""
    return _load_model()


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
