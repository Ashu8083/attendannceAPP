from app.exceptions.exception import AppException


class DatabaseInternalError(AppException):
    """Internal repository/database failure; keeps internal SQL errors hidden from clients."""

    def __init__(self):
        super().__init__(
            message="Something went wrong.",
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
        )
