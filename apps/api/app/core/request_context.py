import logging
import re
from contextvars import ContextVar
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint

logger = logging.getLogger(__name__)

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")


def get_request_id() -> str:
    return request_id_context.get()


async def request_id_middleware(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    incoming = request.headers.get("X-Request-ID", "")
    request_id = incoming if _REQUEST_ID_PATTERN.fullmatch(incoming) else str(uuid4())
    token = request_id_context.set(request_id)
    try:
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "Unhandled request error",
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "internal_error",
                        "message": "An unexpected error occurred",
                        "details": None,
                        "request_id": request_id,
                    }
                },
                headers={"X-Request-ID": request_id},
            )
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        request_id_context.reset(token)
