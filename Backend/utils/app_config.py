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
    shared_rate_limits = os.getenv("SHARED_RATE_LIMITS", "0") == "1"
    chat_rate_limit = int(os.getenv("CHAT_RATE_LIMIT", "20"))

    # Human handoff: if no person answers a waiting customer for this many minutes, the bot takes over again
    handoff_timeout_minutes = int(os.getenv("HANDOFF_TIMEOUT_MINUTES", "5"))

    # The interactive API docs (/docs, /redoc, /openapi.json) map every endpoint: off in production.
    # Set ENABLE_DOCS=1 in a local/dev .env to turn them back on.
    enable_docs = os.getenv("ENABLE_DOCS", "").strip().lower() in ("1", "true", "yes")

    # How many trusted proxies sit in front of the API (Railway's edge = 1). The visitor's real address is
    # that many entries from the end of X-Forwarded-For: the last entries were added by our own proxies and
    # cannot be faked, while anything the visitor puts in front can. Rate limits are keyed on that address,
    # so a wrong value lets one visitor spoof it. 0 = ignore the header and use the direct connection.
    trusted_proxy_count = max(int(os.getenv("TRUSTED_PROXY_COUNT", "1")), 0)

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
    # Connections kept open and shared by the requests (at most 32), and how long a request
    # waits for a free one when all are busy, in seconds
    mysql_pool_size = min(max(int(os.getenv("MYSQL_POOL_SIZE", "10")), 1), 32)
    mysql_pool_wait = float(os.getenv("MYSQL_POOL_WAIT", "10"))

    # Limits that keep the Gemini bill predictable: new customer chats per business per calendar
    # month (the default for new businesses; each business has its own in the DB),
    # and customer messages the bot answers in one chat
    monthly_chat_limit = int(os.getenv("MONTHLY_CHAT_LIMIT", "300"))
    chat_message_limit = int(os.getenv("CHAT_MESSAGE_LIMIT", "50"))
    # Chats with no message for this many days are deleted (leads and bookings stay); 0 = keep forever
    chat_retention_days = int(os.getenv("CHAT_RETENTION_DAYS", "365"))

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
    # Other addresses the site is also served from (e.g. the old Railway address that chats already
    # embedded on customers' sites use), comma-separated: the API accepts requests from them too
    cors_origins = [frontend_url.rstrip("/")] + [o.strip().rstrip("/") for o in os.getenv("EXTRA_ORIGINS", "").split(",") if o.strip()]

    # Owner notifications by email (any SMTP server). Without SMTP_HOST no emails are sent.
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))  # 587 = STARTTLS, 465 = SSL
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER")
    # Or Brevo's email API over HTTPS, for hosts that block SMTP (Railway Hobby). Used instead of SMTP when set;
    # the sender is SMTP_FROM, which must be a verified sender in Brevo.
    brevo_api_key = os.getenv("BREVO_API_KEY")

    # Owner notifications by WhatsApp (Meta WhatsApp Cloud API). Without both, no WhatsApp messages are sent.
    whatsapp_token = os.getenv("WHATSAPP_TOKEN")
    whatsapp_phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    whatsapp_api_version = os.getenv("WHATSAPP_API_VERSION", "v23.0")

    # Customers' chats in WhatsApp and Instagram (a Meta app, see docs/CHANNELS.md). Without them the channels are off.
    meta_app_secret = os.getenv("META_APP_SECRET")  # signs what Meta sends us
    meta_verify_token = os.getenv("META_VERIFY_TOKEN")  # any random string, the same one is typed into Meta's webhook form
    meta_api_version = os.getenv("META_API_VERSION", "v25.0")
    # Owners connect their own WhatsApp number in Meta's window (Embedded Signup): the app's id and the id of a
    # "Facebook Login for Business" configuration. Without both, only a Nova admin can connect a number.
    meta_app_id = os.getenv("META_APP_ID")
    meta_signup_config_id = os.getenv("META_SIGNUP_CONFIG_ID")
    # "Connect Instagram": a second configuration, with an Instagram account and its messages (Unified Login)
    meta_instagram_config_id = os.getenv("META_INSTAGRAM_CONFIG_ID")

    # Google Calendar integration (an OAuth client from Google Cloud, see docs/GOOGLE_CALENDAR.md).
    # Without both, the "Connect Google Calendar" button is off.
    google_client_id = os.getenv("GOOGLE_CLIENT_ID")
    google_client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    # This API's own public address: Google sends the owner back to {backend_url}/api/integrations/google/callback
    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

    # A business gets at most this many notifications per hour (the public chat must not flood the owner)
    notify_hourly_limit = int(os.getenv("NOTIFY_HOURLY_LIMIT", "30"))
