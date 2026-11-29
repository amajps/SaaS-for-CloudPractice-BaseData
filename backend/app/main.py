from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import articles, auth
from .seed import initialize


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(title="BaseData API", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.include_router(auth.router)
app.include_router(articles.router)
app.mount("/swagger-assets", StaticFiles(directory=Path(__file__).with_name("swagger")),
          name="swagger-assets")


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json", title="BaseData API",
        swagger_js_url="/swagger-assets/swagger-ui-bundle.js",
        swagger_css_url="/swagger-assets/swagger-ui.css",
        swagger_favicon_url="/swagger-assets/favicon-32x32.png",
        swagger_ui_parameters={"validatorUrl": None},
    )


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    codes = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND",
             405: "METHOD_NOT_ALLOWED", 422: "INVALID_REQUEST"}
    return JSONResponse(status_code=exc.status_code, headers=exc.headers,
                        content={"error": codes.get(exc.status_code, "REQUEST_FAILED"),
                                 "message": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default validation response includes raw input values.
    fields = ", ".join(sorted({".".join(map(str, err["loc"])) for err in exc.errors()}))
    return JSONResponse(status_code=422, content={
        "error": "INVALID_REQUEST", "message": f"Check the following fields: {fields}."
    })


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok"}
