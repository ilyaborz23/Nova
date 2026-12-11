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


# Login has two steps. The password gives a short "mfa" token that can only finish the login
# with a code from the authenticator app. Only then the owner gets the real session token.
MFA_TOKEN_MINUTES = 10


def create_token(owner_id, business_id):
    """The session token: only after the password AND the two-factor code were checked."""
    expires = datetime.now(timezone.utc) + timedelta(days=AppConfig.jwt_days)
    payload = {"sub": str(owner_id), "business_id": business_id, "mfa": True, "exp": expires}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def create_mfa_token(owner_id, business_id):
    """After the password, before the code: valid only for the /api/auth/2fa routes, for 10 minutes."""
    expires = datetime.now(timezone.utc) + timedelta(minutes=MFA_TOKEN_MINUTES)
    payload = {"sub": str(owner_id), "business_id": business_id, "purpose": "mfa", "exp": expires}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def _decode(credentials):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not logged in")
    try:
        return jwt.decode(credentials.credentials, _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")


def _token_payload(credentials):
    """(owner_id, business_id) of a full session token. Tokens from before 2FA, or half-way
    login tokens, are refused."""
    payload = _decode(credentials)
    if payload.get("mfa") is not True or payload.get("purpose"):
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    try:
        return int(payload["sub"]), int(payload["business_id"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Session expired, please log in again")


def get_mfa_owner(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    """FastAPI dependency for the second login step: (owner_id, business_id) from the short mfa token."""
    payload = _decode(credentials)
    if payload.get("purpose") != "mfa":
        raise HTTPException(status_code=401, detail="Log in with your email and password first")
    try:
        return int(payload["sub"]), int(payload["business_id"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Log in with your email and password first")


def get_business_id(credentials: HTTPAuthorizationCredentials = Depends(bearer), dal=Depends(get_dal)):
    """FastAPI dependency: the business of the logged-in owner, or 401.
    A business blocked by a Nova admin is logged out at once (403)."""
    _, business_id = _token_payload(credentials)
    row = dal.get_scalar(
        "SELECT b.is_active, o.totp_enabled FROM businesses b JOIN owners o ON o.id = b.owner_id WHERE b.id = %s",
        (business_id,),
    )
    # No two-factor login yet (a session from before it was required): log in again and set it up
    if not row or not row["totp_enabled"]:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    if not row["is_active"]:
        raise HTTPException(status_code=403, detail="This account is blocked. Contact Nova support.")
    return business_id


def get_admin_id(credentials: HTTPAuthorizationCredentials = Depends(bearer), dal=Depends(get_dal)):
    """FastAPI dependency: the logged-in owner, only if they are a Nova admin (checked in the DB, not the token)."""
    owner_id, _ = _token_payload(credentials)
    row = dal.get_scalar("SELECT is_admin, totp_enabled FROM owners WHERE id = %s", (owner_id,))
    # Made an admin while logged in, without two-factor login: log in again and set it up first
    if not row or not row["totp_enabled"]:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    if not row["is_admin"]:
        raise HTTPException(status_code=403, detail="Admins only")
    return owner_id
