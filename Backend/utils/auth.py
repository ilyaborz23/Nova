from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from utils.app_config import AppConfig

bearer = HTTPBearer(auto_error=False)


# bcrypt reads only the first 72 bytes of a password (and refuses longer input)
def hash_password(password):
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def check_password(password, password_hash):
    return bcrypt.checkpw(password.encode()[:72], password_hash.encode())


def _secret():
    if not AppConfig.jwt_secret or len(AppConfig.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET in .env must be set to a random string of 32+ characters")
    return AppConfig.jwt_secret


def create_token(owner_id, business_id):
    expires = datetime.now(timezone.utc) + timedelta(days=AppConfig.jwt_days)
    payload = {"sub": str(owner_id), "business_id": business_id, "exp": expires}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def get_business_id(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    """FastAPI dependency: the business of the logged-in owner, or 401."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Not logged in")
    try:
        payload = jwt.decode(credentials.credentials, _secret(), algorithms=["HS256"])
        return int(payload["business_id"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
