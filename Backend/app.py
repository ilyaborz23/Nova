import logging
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError
from logic.retention_logic import start_retention_job
from routes.admin_routes import router as admin_router
from routes.auth_routes import router as auth_router
from routes.business_routes import router as business_router
from routes.channel_routes import router as channel_router
from routes.integrations_routes import public_router as integrations_public_router
from routes.integrations_routes import router as integrations_router
from routes.public_routes import router as public_router
from utils.app_config import AppConfig

@asynccontextmanager
async def lifespan(app):
    # The rate limits (login, chat, 2FA codes) are kept in this process's memory, so the API must run as a
    # single worker: with several, each would count separately and a visitor could send N times as much.
    logging.getLogger("nova").info(
        "Nova API starting. Rate limits are in-memory - run a single worker. "
        "Trusting %d proxy hop(s) for the client IP (TRUSTED_PROXY_COUNT).",
        AppConfig.trusted_proxy_count,
    )
    start_retention_job()  # deletes old chats once a day
    yield


# The interactive docs expose the whole API surface, so they are off unless ENABLE_DOCS is set (dev only).
_docs = dict(docs_url="/docs", redoc_url="/redoc", openapi_url="/openapi.json") if AppConfig.enable_docs \
    else dict(docs_url=None, redoc_url=None, openapi_url=None)
app = FastAPI(title="Nova for Business API", lifespan=lifespan, **_docs)

# Allow the React app (another port) to call this API.
# The chat widget on customers' sites is an iframe of the React app, so this is the only origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=AppConfig.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Defence-in-depth headers on every API response (the edge terminates TLS, but these travel to the browser):
# HSTS keeps clients on HTTPS, nosniff stops content-type guessing, and no Referer leaks addresses with tokens.
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


app.include_router(auth_router)
app.include_router(business_router)
app.include_router(integrations_router)
app.include_router(integrations_public_router)
app.include_router(public_router)
app.include_router(admin_router)
app.include_router(channel_router)


@app.exception_handler(MySQLError)
def mysql_error_handler(request: Request, err: MySQLError):
    # The details (tables, columns) go to the server log only, never to the visitor
    logging.getLogger("nova").error("Database error on %s: %s", request.url.path, err.msg)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


@app.get("/")
def home():
    return {"message": "Nova for Business API is running."}


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
