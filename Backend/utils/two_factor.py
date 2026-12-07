import hashlib
import hmac
import secrets
import time
import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken
from utils.app_config import AppConfig

ISSUER = "Nova"
RECOVERY_CODE_COUNT = 10
# Codes from one 30-second step before or after are accepted too (the phone's clock may be a bit off)
ALLOWED_DRIFT_STEPS = 1


def _fernet():
    key = AppConfig.totp_encryption_key
    if not key:
        raise RuntimeError("TOTP_ENCRYPTION_KEY in .env must be set (see .env.example)")
    return Fernet(key.encode())


def new_secret():
    return pyotp.random_base32()


def encrypt_secret(secret):
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(token):
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise RuntimeError("Cannot read a two-factor secret: TOTP_ENCRYPTION_KEY was changed")


def setup_info(secret, email):
    """What the owner needs to add Nova to an authenticator app: the QR code (an SVG data URI) and the key."""
    uri = pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER)
    return {
        "secret": secret,
        "otpauth_uri": uri,
        "qr_svg": segno.make(uri, error="m").svg_data_uri(scale=5, border=2),
    }


def check_code(secret, code, last_step):
    """The 30-second step of a correct 6-digit code, or None.
    A step at or before `last_step` was already used: a code works only once."""
    code = (code or "").replace(" ", "")
    if len(code) != 6 or not code.isdigit():
        return None
    totp = pyotp.TOTP(secret)
    now_step = int(time.time()) // totp.interval
    for step in range(now_step - ALLOWED_DRIFT_STEPS, now_step + ALLOWED_DRIFT_STEPS + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp.at(step * totp.interval), code):
            return step
    return None


# ---------- recovery codes ----------

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: easy to type from paper


def new_recovery_codes():
    """10 codes like "k7wq-3mzp-x9df" (about 60 bits each)."""
    return [
        "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
        for _ in range(RECOVERY_CODE_COUNT)
    ]


def hash_recovery_code(code):
    """HMAC with the server key: a leaked DB alone does not give the codes away."""
    normalized = (code or "").strip().lower().replace(" ", "").replace("-", "")
    key = (AppConfig.totp_encryption_key or "").encode()
    return hmac.new(key, normalized.encode(), hashlib.sha256).hexdigest()
