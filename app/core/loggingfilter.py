import logging
from app.core.request_context import request_id_ctx

class LoggingFilter(logging.Filter):

    def filter(self, record):

        try:
            request_id = request_id_ctx.get()
        except LookupError:
            request_id = None

        record.request_id = request_id or "-"

        return True