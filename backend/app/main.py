import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.logging_config import setup_logging
from app.middleware import RequestIDMiddleware
from app.routes.admin import router as admin_router
from app.routes.auth import router as auth_router
from app.routes.leaderboard import router as leaderboard_router
from app.routes.locations import router as locations_router
from app.routes.missions import router as missions_router
from app.routes.tags import router as tags_router
from app.routes.users import router as users_router

setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(title="Baken API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestIDMiddleware)

app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(users_router, prefix="/api/v1/users", tags=["users"])
app.include_router(locations_router, prefix="/api/v1/locations", tags=["locations"])
app.include_router(missions_router, prefix="/api/v1/missions", tags=["missions"])
app.include_router(tags_router, prefix="/api/v1/tags", tags=["tags"])
app.include_router(leaderboard_router, prefix="/api/v1/leaderboard", tags=["leaderboard"])
app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "code" in exc.detail and "message" in exc.detail:
        error = exc.detail
    elif exc.status_code == status.HTTP_401_UNAUTHORIZED:
        # FastAPI-Users' authenticator raises a bare 401 (no detail dict) for a
        # missing/expired/invalid bearer token — api-contract.md's error-codes reference.
        error = {"code": "UNAUTHENTICATED", "message": "Missing or invalid authentication token."}
    else:
        error = {"code": "HTTP_ERROR", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": error})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first_error = exc.errors()[0]
    field = ".".join(str(part) for part in first_error["loc"] if part != "body")
    message = f"{field}: {first_error['msg']}" if field else first_error["msg"]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": {"code": "VALIDATION_ERROR", "message": message}},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled_exception", exc_info=exc, extra={"path": request.url.path})
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}},
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
