import os
from dotenv import load_dotenv


# override=True: values in .env always win, also after an auto-reload
load_dotenv(override=True)


class AppConfig:
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    # How many of the latest messages are sent to Gemini as context
    history_limit = int(os.getenv("HISTORY_LIMIT", "20"))

    mysql_host = os.getenv("MYSQL_HOST", "localhost")
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_password = os.getenv("MYSQL_PASSWORD", "")
    mysql_database = os.getenv("MYSQL_DATABASE", "GeminiDB")

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
