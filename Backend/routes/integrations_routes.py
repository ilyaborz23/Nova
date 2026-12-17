import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from logic.business_logic import BusinessLogic
from logic.channel_logic import ChannelLogic, ChannelTakenError
from logic.integrations_logic import IntegrationsLogic
from services import google_calendar_service as google
from services import meta_service as meta
from services import webhook_service as webhook
from services.crm_slots_service import CrmSlots
from utils.app_config import AppConfig
from utils.auth import _secret, get_business_id
from utils.dal import get_dal
from utils.rate_limit import RateLimiter

logger = logging.getLogger("nova.integrations")

# The owner's Integrations page (login required)
router = APIRouter(prefix="/api/business/integrations", tags=["integrations (owner)"])
# Where Google sends the owner back after they allowed access (no login token: the signed `state` tells who it is)
public_router = APIRouter(prefix="/api/integrations", tags=["integrations (callbacks)"])

test_limiter = RateLimiter(5, window=600, scope="integrations_routes.test_limiter")
STATE_MINUTES = 10


class WhatsAppSignupModel(BaseModel):
    """Body of POST /api/business/integrations/whatsapp/connect: what Meta's window gave the owner's browser"""
    code: str = Field(min_length=10, max_length=2000)
    account_id: str = Field(pattern=r"^[0-9]{5,30}$")
    phone_number_id: Optional[str] = Field(default=None, pattern=r"^[0-9]{5,30}$")
    in_phone_app: bool = False  # the number stays in the WhatsApp Business app too


class WebhookModel(BaseModel):
    """Body of PUT /api/business/integrations/webhook"""
    url: str = Field(max_length=500)


# GET /api/business/integrations - every integration: connected or not, account, the latest error
@router.get("")
def get_integrations(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    channels = ChannelLogic(dal).overview(business_id)
    channels["instagram"]["available"] = meta.instagram_configured()
    channels["whatsapp"]["available"] = meta.whatsapp_configured()
    channels["whatsapp"]["signup"] = meta.whatsapp_signup()  # null: only a Nova admin connects numbers
    return {**IntegrationsLogic(dal).overview(business_id), **channels}


def signed_state(business_id, purpose):
    """Who goes to Google's / Instagram's page: it comes back with them, signed."""
    return jwt.encode({
        "business_id": business_id,
        "purpose": purpose,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=STATE_MINUTES),
    }, _secret(), algorithm="HS256")


def state_business(state, purpose):
    """The business id of a `state` we signed, or None if it is wrong or too old."""
    try:
        payload = jwt.decode(state, _secret(), algorithms=["HS256"])
        return int(payload["business_id"]) if payload.get("purpose") == purpose else None
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


# ---------- Google Calendar ----------

# POST /api/business/integrations/google/start - the Google page to open (the browser goes there)
@router.post("/google/start")
def start_google(business_id=Depends(get_business_id)):
    if not google.configured():
        raise HTTPException(status_code=503, detail="Google Calendar is not set up on this Nova server yet")
    return {"url": google.auth_url(signed_state(business_id, "google-calendar"))}


def back_to_dashboard(result, detail=None, service="google"):
    params = {service: result}
    if detail:
        params["detail"] = detail[:200]
    return RedirectResponse(f"{AppConfig.frontend_url}/dashboard/integrations?{urlencode(params)}", status_code=303)


# GET /api/integrations/google/callback?code=...&state=... - Google sends the owner here
@public_router.get("/google/callback", include_in_schema=False)
def google_callback(state: str = "", code: str = "", error: str = Query("", max_length=100), dal=Depends(get_dal)):
    business_id = state_business(state, "google-calendar")
    if not business_id:
        return back_to_dashboard("error", "The link is too old. Press Connect again.")
    if error or not code:
        return back_to_dashboard("cancelled")
    business = BusinessLogic(dal).get_business(business_id)
    if not business or not business["is_active"]:
        return back_to_dashboard("error", "This business is not active")
    try:
        email, refresh_token = google.connect(code)
    except google.CalendarError as err:
        logger.error("Google Calendar connect of business %s failed: %s", business_id, err)
        return back_to_dashboard("error", str(err))

    # Connecting again replaces the old token. It is not revoked: for the same Google account,
    # revoking it would also cancel the new one Google just gave.
    IntegrationsLogic(dal).save(business_id, "google_calendar", email, refresh_token)
    return back_to_dashboard("connected")


# DELETE /api/business/integrations/google - disconnect (also takes Nova's access back in Google)
@router.delete("/google", status_code=204)
def disconnect_google(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    token = IntegrationsLogic(dal).delete(business_id, "google_calendar")
    if token:
        google.revoke(token)


# ---------- Instagram, WhatsApp ----------

# POST /api/business/integrations/instagram/start - the Instagram page to open (the browser goes there)
@router.post("/instagram/start")
def start_instagram(business_id=Depends(get_business_id)):
    if not meta.instagram_configured():
        raise HTTPException(status_code=503, detail="Instagram is not set up on this Nova server yet")
    return {"url": meta.instagram_auth_url(signed_state(business_id, "instagram"))}


# GET /api/integrations/instagram/callback?code=...&state=... - Instagram sends the owner here
@public_router.get("/instagram/callback", include_in_schema=False)
def instagram_callback(state: str = "", code: str = "", error: str = Query("", max_length=100), dal=Depends(get_dal)):
    business_id = state_business(state, "instagram")
    if not business_id:
        return back_to_dashboard("error", "The link is too old. Press Connect again.", "instagram")
    if error or not code:
        return back_to_dashboard("cancelled", None, "instagram")
    business = BusinessLogic(dal).get_business(business_id)
    if not business or not business["is_active"]:
        return back_to_dashboard("error", "This business is not active", "instagram")
    channels = ChannelLogic(dal)
    try:
        account, username, token, expires_at = meta.instagram_connect(code)
        if channels.taken(business_id, "instagram", account):
            raise ChannelTakenError()
        meta.instagram_subscribe(account, token)
        channels.save(business_id, "instagram", account, username, token, expires_at)
    except ChannelTakenError:
        return back_to_dashboard("error", "This account is already connected to another Nova business.", "instagram")
    except meta.MetaError as err:
        logger.error("Instagram connect of business %s failed: %s", business_id, err)
        return back_to_dashboard("error", str(err), "instagram")
    return back_to_dashboard("connected", None, "instagram")


# POST /api/business/integrations/whatsapp/connect - the owner finished Meta's window (Embedded Signup)
@router.post("/whatsapp/connect")
def connect_whatsapp(body: WhatsAppSignupModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    if not meta.whatsapp_signup():
        raise HTTPException(status_code=503, detail="WhatsApp is not set up on this Nova server yet")
    test_limiter.check(f"whatsapp-{business_id}", "Too many tries. Please wait a few minutes.")
    channels = ChannelLogic(dal)
    try:
        token, expires_at = meta.whatsapp_signup_token(body.code)
        phone_number_id, number = meta.whatsapp_signup_number(body.account_id, body.phone_number_id, token)
        if channels.taken(business_id, "whatsapp", phone_number_id):
            raise ChannelTakenError()
        meta.whatsapp_signup_finish(body.account_id, phone_number_id, token, body.in_phone_app)
        channels.save(business_id, "whatsapp", phone_number_id, number, token, expires_at)
    except ChannelTakenError:
        raise HTTPException(status_code=409, detail="This number is already connected to another Nova business.")
    except meta.MetaError as err:
        logger.error("WhatsApp connect of business %s failed: %s", business_id, err)
        raise HTTPException(status_code=400, detail=str(err))
    return {"account": number}


# DELETE /api/business/integrations/instagram, /whatsapp - the bot stops answering there
@router.delete("/instagram", status_code=204)
def disconnect_instagram(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    ChannelLogic(dal).delete(business_id, "instagram")


@router.delete("/whatsapp", status_code=204)
def disconnect_whatsapp(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    ChannelLogic(dal).delete(business_id, "whatsapp")


# ---------- webhook (Make, Zapier, a CRM) ----------

# PUT /api/business/integrations/webhook - { url }: save the address (a new signing key the first time)
@router.put("/webhook")
def save_webhook(body: WebhookModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    try:
        url = webhook.check_url(body.url)
    except webhook.WebhookError as err:
        raise HTTPException(status_code=400, detail=str(err))
    logic = IntegrationsLogic(dal)
    current = logic.webhook(business_id)
    logic.save(business_id, "webhook", url, current[1] if current else webhook.new_secret())
    return logic.overview(business_id)


# DELETE /api/business/integrations/webhook
@router.delete("/webhook", status_code=204)
def delete_webhook(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    IntegrationsLogic(dal).delete(business_id, "webhook")


# ---------- free times from a CRM ----------

# PUT /api/business/integrations/availability - { url }: Nova asks this address for the busy times before it books.
# Saved only if it answers correctly now: with a broken address the bot could not book at all.
@router.put("/availability")
def save_availability(body: WebhookModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    test_limiter.check(f"availability-{business_id}", "Too many tries. Please wait a few minutes.")
    logic = IntegrationsLogic(dal)
    current = logic.webhook(business_id, "availability")
    secret = current[1] if current else webhook.new_secret()
    try:
        url = webhook.check_url(body.url)
        busy = CrmSlots(BusinessLogic(dal).get_business(business_id), url, secret).check()
    except (webhook.WebhookError, google.CalendarError) as err:
        raise HTTPException(status_code=400, detail=f"Not saved. {err}")
    logic.save(business_id, "availability", url, secret)
    return {"busy_tomorrow": busy}


# DELETE /api/business/integrations/availability
@router.delete("/availability", status_code=204)
def delete_availability(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    IntegrationsLogic(dal).delete(business_id, "availability")


# POST /api/business/integrations/webhook/test - sends an example booking now, answers whether it arrived
@router.post("/webhook/test")
def test_webhook(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    test_limiter.check(f"business-{business_id}", "Too many tests. Please wait a few minutes.")
    logic = IntegrationsLogic(dal)
    hook = logic.webhook(business_id)
    if not hook:
        raise HTTPException(status_code=400, detail="Save the address first")
    business = BusinessLogic(dal).get_business(business_id)
    example = {
        "test": True, "booking_id": 0, "name": "Dan Cohen", "phone": "052-1234567", "service": "Men's haircut",
        "starts_at": (datetime.now() + timedelta(days=1)).replace(hour=17, minute=0, second=0, microsecond=0),
        "duration_minutes": 30, "note": "This is a test from Nova",
    }
    body = webhook.payload(business, "booking", None, example)
    try:
        webhook.send(hook[0], hook[1], body["event"], body)
    except webhook.WebhookError as err:
        logic.record_result(business_id, "webhook", err)
        raise HTTPException(status_code=400, detail=str(err))
    logic.record_result(business_id, "webhook")
    return {"ok": True}
