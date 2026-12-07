from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from utils.app_config import AppConfig
from utils.dal import get_dal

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


def _token_payload(credentials):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not logged in")
    try:
        payload = jwt.decode(credentials.credentials, _secret(), algorithms=["HS256"])
        return int(payload["sub"]), int(payload["business_id"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Session expired, please log in again")


def get_business_id(credentials: HTTPAuthorizationCredentials = Depends(bearer), dal=Depends(get_dal)):
    """FastAPI dependency: the business of the logged-in owner, or 401.
    A business blocked by a Nova admin is logged out at once (403)."""
    _, business_id = _token_payload(credentials)
    row = dal.get_scalar("SELECT is_active FROM businesses WHERE id = %s", (business_id,))
    if not row:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    if not row["is_active"]:
        raise HTTPException(status_code=403, detail="This account is blocked. Contact Nova support.")
    return business_id


def get_admin_id(credentials: HTTPAuthorizationCredentials = Depends(bearer), dal=Depends(get_dal)):
    """FastAPI dependency: the logged-in owner, only if they are a Nova admin (checked in the DB, not the token)."""
    owner_id, _ = _token_payload(credentials)
    row = dal.get_scalar("SELECT is_admin FROM owners WHERE id = %s", (owner_id,))
    if not row:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    if not row["is_admin"]:
        raise HTTPException(status_code=403, detail="Admins only")
    return owner_id
