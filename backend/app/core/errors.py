from fastapi import status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import Request


async def request_validation_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    del request
    del exc
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Invalid request data.",
            "error": {
                "code": "invalid_request",
                "message": "Invalid request data.",
            },
        },
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    del request
    del exc
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected internal error occurred.",
            "error": {
                "code": "internal_error",
                "message": "An unexpected internal error occurred.",
            },
        },
    )
