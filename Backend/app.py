import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError
from routes.conversations_routes import router as conversations_router
from utils.app_config import AppConfig

app = FastAPI(title="ChatGPT Clone API")

# Allow the React app (another port) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[AppConfig.frontend_url],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conversations_router)


@app.exception_handler(MySQLError)
def mysql_error_handler(request: Request, err: MySQLError):
    return JSONResponse(status_code=500, content={"detail": f"Database error: {err.msg}"})


@app.get("/")
def home():
    return {"message": "Gemini Clone API is running. Docs: /docs"}


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
