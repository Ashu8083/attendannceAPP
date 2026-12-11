import asyncio

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging_config import logger
from app.exceptions.custom_exception import EmployeeNotFound, FaceNotFound
from app.face_model.face_embedding import (
    extract_face_embedding_db,
    get_inference_semaphore,
)
from app.face_model.face_matcher import arcface_match
from app.models.employee_face_model import EmployeeFaceModel
from app.redis_config.redis_config import FaceEmbeddingCache
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo


class EmployeeFaceService:
    def __init__(
        self,
        db: AsyncSession,
        employee_repo: EmployeeRepo,
        employee_face_repo: EmployeeFaceRepo,
        face_cache: FaceEmbeddingCache | None = None,
    ):
        self.db = db
        self.employee_repo = employee_repo
        self.employee_face_repo = employee_face_repo
        self.face_cache = face_cache

    async def register_employee_face(self, image_byte: bytes, request: Request):
        async with get_inference_semaphore():
            embedding = await asyncio.to_thread(extract_face_embedding_db, image_byte)
        employee_id = await self.employee_repo.check_employee_exist_by_employee_id(
            employee_id=request.state.auth.employee_id,
            organisation_id=request.state.auth.organisation_id,
        )
        logger.info("employee id in request %s", request.state.auth.employee_id)
        if not employee_id:
            raise EmployeeNotFound()

        existing_face = await self.employee_face_repo.get_by_employee_id(employee_id=employee_id)
        if not existing_face:
            face_model = EmployeeFaceModel(
                employee_id=employee_id,
                embedding=embedding,
            )
            saved = await self.employee_face_repo.create(face_model)
        else:
            existing_face.embedding = embedding
            saved = await self.employee_face_repo.update(existing_face)

        if self.face_cache is not None:
            await self.face_cache.set_embedding(employee_id, embedding)
        return saved

    async def verify_employee_face(self, request: Request, image_byte: bytes):
        employee_id = await self.employee_repo.check_employee_exist_by_employee_id(
            employee_id=request.state.auth.employee_id,
            organisation_id=request.state.auth.organisation_id,
        )
        if not employee_id:
            raise EmployeeNotFound()

        stored_embedding = (
            await self.face_cache.get_embedding(employee_id)
            if self.face_cache is not None
            else None
        )
        if not stored_embedding:
            stored_embedding = await self.employee_face_repo.get_embedding_by_employee_id(
                employee_id=employee_id
            )
            if not stored_embedding:
                raise FaceNotFound()
            if self.face_cache is not None:
                await self.face_cache.set_embedding(employee_id, stored_embedding)

        async with get_inference_semaphore():
            live_embedding = await asyncio.to_thread(extract_face_embedding_db, image_byte)
        face_similarity, confidence = await asyncio.to_thread(
            arcface_match,
            stored_embedding,
            live_embedding,
        )
        return {
            "face_similarity": face_similarity,
            "confidence": confidence,
        }
