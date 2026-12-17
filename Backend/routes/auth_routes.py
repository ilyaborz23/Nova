from typing import Optional
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from logic.business_logic import BlockedError, BusinessLogic, EmailTakenError
from logic.two_factor_logic import TwoFactorLogic
from models.business_models import LoginModel, RegisterModel
from utils.auth import create_mfa_token, create_token, get_mfa_owner
from utils.dal import get_dal
from services.site_preview_service import cached, preview
from services.site_reader import SiteReadError
from utils.rate_limit import RateLimiter, client_ip, code_limiter, limit_login

# Every owner logs in in two steps: email + password, then a code from an authenticator app (two-factor login).
# Right after sign-up the owner sets the app up, so no account works on a password alone:
#   1. register / login with email + password  -> { mfa_token, mfa: "setup" | "verify" }
#   2a. first time: /2fa/setup (QR code) -> /2fa/enable with a code from the app -> { token, business, recovery_codes }
#   2b. later:      /2fa/verify with a code from the app (or a recovery code)   -> { token, business }
router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger("nova.auth")

BLOCKED_MESSAGE = "This account is blocked. Contact Nova support."
TOO_MANY_CODES = "Too many wrong codes. Please wait 5 minutes."


def wrong_code(owner_id, detail="Wrong code"):
    code_limiter.record(f"owner-{owner_id}")
    raise HTTPException(status_code=400, detail=detail)


class CodeModel(BaseModel):
    """Body of POST /api/auth/2fa/enable"""
    code: str = Field(min_length=6, max_length=8)


class VerifyModel(BaseModel):
    """Body of POST /api/auth/2fa/verify: a code from the app, or one recovery code"""
    code: Optional[str] = Field(default=None, max_length=8)
    recovery_code: Optional[str] = Field(default=None, max_length=20)


def after_password(owner_id, business, dal):
    """The password is right. The owner gets a short token for the 2FA step, and which 2FA step comes next."""
    mfa = "verify" if TwoFactorLogic(dal).is_enabled(owner_id) else "setup"
    return {"mfa_token": create_mfa_token(owner_id, business["id"]), "mfa": mfa}


class SitePreviewModel(BaseModel):
    """Body of POST /api/auth/site-preview"""
    url: str = Field(max_length=500)
    language: str = Field(default="en", max_length=5)


# Open to anyone and every look costs a Gemini call: 5 new sites an hour per visitor (a repeat is free)
preview_limiter = RateLimiter(5, window=3600, scope="auth_routes.preview_limiter")


# POST /api/auth/site-preview - sign-up step 1: Nova looks at the site and says what it understood.
# { host, name, summary, offers, offers_total, kind, bookings, sells_online }
@router.post("/site-preview")
def site_preview(body: SitePreviewModel, request: Request):
    try:
        if not cached(body.url, body.language):
            preview_limiter.check(client_ip(request), "Too many sites checked. Please try again in an hour.")
        return preview(body.url, body.language)
    except SiteReadError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except HTTPException:
        raise
    except Exception:
        logger.exception("Site preview failed for %s", body.url)
        raise HTTPException(status_code=502, detail="Nova could not look at the site right now. You can go on without it.")


# POST /api/auth/register - a new owner and their business
@router.post("/register", status_code=201, dependencies=[Depends(limit_login)])
def register(body: RegisterModel, dal=Depends(get_dal)):
    try:
        owner_id, business = BusinessLogic(dal).register(
            body.email, body.password, body.business_name.strip(), body.plan or "start")
    except EmailTakenError:
        raise HTTPException(status_code=409, detail="This email is already registered")
    return after_password(owner_id, business, dal)


# POST /api/auth/login - email + password (then the 2FA code)
@router.post("/login", dependencies=[Depends(limit_login)])
def login(body: LoginModel, dal=Depends(get_dal)):
    try:
        result = BusinessLogic(dal).login(body.email, body.password)
    except BlockedError:
        raise HTTPException(status_code=403, detail=BLOCKED_MESSAGE)
    if not result:
        raise HTTPException(status_code=401, detail="Wrong email or password")
    owner_id, business = result
    return after_password(owner_id, business, dal)


def owner_for_code_step(mfa_owner, dal):
    owner_id, business_id = mfa_owner
    # Only wrong codes count (see wrong_code): 5 wrong codes lock the code step for 5 minutes
    code_limiter.check(f"owner-{owner_id}", TOO_MANY_CODES, count=False)
    owner = TwoFactorLogic(dal).get_owner(owner_id)
    business = BusinessLogic(dal).get_business(business_id)
    if not owner or not business:
        raise HTTPException(status_code=401, detail="Log in with your email and password first")
    if not business["is_active"]:
        raise HTTPException(status_code=403, detail=BLOCKED_MESSAGE)
    return owner, business


# POST /api/auth/2fa/setup - a new secret: the QR code to scan with the authenticator app
@router.post("/2fa/setup")
def setup(mfa_owner=Depends(get_mfa_owner), dal=Depends(get_dal)):
    owner = TwoFactorLogic(dal).get_owner(mfa_owner[0])
    if not owner:
        raise HTTPException(status_code=401, detail="Log in with your email and password first")
    if owner["totp_enabled"]:
        raise HTTPException(status_code=409, detail="Two-factor login is already on")
    return TwoFactorLogic(dal).start_setup(owner)


# POST /api/auth/2fa/enable - the first code from the app turns 2FA on and logs in
@router.post("/2fa/enable")
def enable(body: CodeModel, mfa_owner=Depends(get_mfa_owner), dal=Depends(get_dal)):
    owner, business = owner_for_code_step(mfa_owner, dal)
    logic = TwoFactorLogic(dal)
    if owner["totp_enabled"]:
        raise HTTPException(status_code=409, detail="Two-factor login is already on")
    if not owner["totp_secret"]:
        raise HTTPException(status_code=400, detail="Start the setup first")
    if not logic.check_app_code(owner, body.code):
        wrong_code(owner["id"], "Wrong code. Check the time on your phone and try the new code.")
    recovery_codes = logic.enable(owner["id"])
    return {"token": create_token(owner["id"], business["id"]), "business": business,
            "recovery_codes": recovery_codes}


# POST /api/auth/2fa/verify - the code from the app (or a recovery code) finishes the login
@router.post("/2fa/verify")
def verify(body: VerifyModel, mfa_owner=Depends(get_mfa_owner), dal=Depends(get_dal)):
    owner, business = owner_for_code_step(mfa_owner, dal)
    logic = TwoFactorLogic(dal)
    if not owner["totp_enabled"]:
        raise HTTPException(status_code=400, detail="Set up two-factor login first")
    if body.recovery_code:
        ok = logic.use_recovery_code(owner["id"], body.recovery_code)
    else:
        ok = logic.check_app_code(owner, body.code)
    if not ok:
        wrong_code(owner["id"])
    return {"token": create_token(owner["id"], business["id"]), "business": business,
            "recovery_codes_left": logic.recovery_codes_left(owner["id"])}
