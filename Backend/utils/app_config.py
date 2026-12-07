import os
from dotenv import load_dotenv


# override=True: values in .env always win, also after an auto-reload
load_dotenv(override=True)


class AppConfig:
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    embedding_model = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    embedding_size = 768
    # How many of the latest messages are sent to Gemini as context
    history_limit = int(os.getenv("HISTORY_LIMIT", "20"))

    # RAG: how many knowledge base chunks are added to a prompt, and how similar they must be
    rag_top_k = int(os.getenv("RAG_TOP_K", "4"))
    rag_min_score = float(os.getenv("RAG_MIN_SCORE", "0.55"))
    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "5"))

    # Public chat: messages one visitor (IP) may send per minute
    chat_rate_limit = int(os.getenv("CHAT_RATE_LIMIT", "20"))

    # Human handoff: if no person answers a waiting customer for this many minutes, the bot takes over again
    handoff_timeout_minutes = int(os.getenv("HANDOFF_TIMEOUT_MINUTES", "5"))

    # Signs the owners' login tokens. Must be a long random secret.
    jwt_secret = os.getenv("JWT_SECRET")
    jwt_days = int(os.getenv("JWT_DAYS", "7"))

    # Encrypts the owners' two-factor secrets in the DB (a Fernet key). Changing it turns off everyone's 2FA setup.
    totp_encryption_key = os.getenv("TOTP_ENCRYPTION_KEY")

    mysql_host = os.getenv("MYSQL_HOST", "localhost")
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_password = os.getenv("MYSQL_PASSWORD", "")
    mysql_database = os.getenv("MYSQL_DATABASE", "NovaDB")

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
