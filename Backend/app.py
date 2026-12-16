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
    start_retention_job()  # deletes old chats once a day
    yield


app = FastAPI(title="Nova for Business API", lifespan=lifespan)

# Allow the React app (another port) to call this API.
# The chat widget on customers' sites is an iframe of the React app, so this is the only origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=AppConfig.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    return {"message": "Nova for Business API is running. Docs: /docs"}


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
