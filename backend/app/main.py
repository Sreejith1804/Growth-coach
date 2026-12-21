import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.api import auth, focus, learning, money, news, plans, strengths, time, tutor, weekly
from app.core.security import AppError

logging.basicConfig(level=logging.INFO, format='{"time":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("coach")
app = FastAPI(title="Personal Growth Coach", version="1.0.0")

API_PREFIX = "/api/v1"
for module in (auth, time, plans, focus, tutor, news, weekly, learning, money, strengths):
    app.include_router(module.router, prefix=API_PREFIX)


def error(status: int, code: str, message: str):
    return JSONResponse({"error": {"code": code, "message": message}}, status)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return error(exc.status_code, exc.code, str(exc.detail))


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    code_map = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        422: "validation_error",
        429: "rate_limited",
    }
    return error(exc.status_code, code_map.get(exc.status_code, "http_error"), str(exc.detail))


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return error(422, "validation_error", "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()))


@app.middleware("http")
async def log_requests(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error")
        return error(500, "internal_error", "Something went wrong")
    log.info("%s %s %s", request.method, request.url.path, response.status_code)
    return response
