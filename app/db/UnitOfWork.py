from app.core.logging_config import logger


class UnitOfWork:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            logger.error("Transaction rolled back in __exit__: %s", exc_val)
            self.db.rollback()
            return False

        try:
            self.db.commit()
        except Exception as exc:
            logger.exception("Commit failed in __exit__, rolling back: %s", exc)
            self.db.rollback()
            raise

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            logger.error("Transaction rolled back in __aexit__: %s", exc_val)
            await self.db.rollback()
            return False

        try:
            await self.db.commit()
        except Exception as exc:
            logger.exception("Commit failed in __aexit__, rolling back: %s", exc)
            await self.db.rollback()
            raise
