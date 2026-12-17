from collections.abc import Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from bibliotheque.routers.books import router as books_router


app = FastAPI()
app.include_router(books_router)


@app.middleware("http")
async def validate_technical_query_params(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    technical_paths = {
        app.openapi_url,
        app.docs_url,
        app.redoc_url,
    }
    if request.method == "GET" and request.url.path in technical_paths and request.query_params:
        return JSONResponse(status_code=422, content={"detail": "Paramètre de requête inconnu."})
    return await call_next(request)


@app.exception_handler(StarletteHTTPException)
async def translate_http_exception(request: Request, exc: StarletteHTTPException) -> Response:
    messages = {
        (404, "Not Found"): "Ressource introuvable.",
        (405, "Method Not Allowed"): "Méthode non autorisée.",
    }
    detail = messages.get((exc.status_code, exc.detail)) if isinstance(exc.detail, str) else None
    if detail is not None:
        return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=exc.headers)
    return await http_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def translate_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    is_path_error = any(error["loc"][0] == "path" for error in exc.errors())
    if is_path_error:
        detail = "Identifiant invalide."
    elif any(error["loc"][0] == "query" for error in exc.errors()):
        detail = "Paramètre de requête invalide."
    else:
        detail = "Donnée invalide."
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/health")
def health(request: Request) -> dict[str, str]:
    if request.query_params:
        raise HTTPException(status_code=422, detail="Paramètre de requête inconnu.")
    return {"status": "ok"}