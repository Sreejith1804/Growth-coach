import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.api import auth, plans, time, tutor

logging.basicConfig(level=logging.INFO, format='{"time":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("coach")
app = FastAPI(title="Personal Growth Coach")
for module in (auth, time, plans, tutor):
    app.include_router(module.router)

def error(status: int, message: str):
    return JSONResponse({"error": {"message": message}}, status)

@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return error(exc.status_code, exc.detail)

@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return error(422, "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()))

@app.middleware("http")
async def log_requests(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error")
        return error(500, "Something went wrong")
    log.info("%s %s %s", request.method, request.url.path, response.status_code)
    return response
