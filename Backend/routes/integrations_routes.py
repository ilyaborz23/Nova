import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from logic.business_logic import BusinessLogic
from logic.integrations_logic import IntegrationsLogic
from services import google_calendar_service as google
from services import webhook_service as webhook
from utils.app_config import AppConfig
from utils.auth import _secret, get_business_id
from utils.dal import get_dal
from utils.rate_limit import RateLimiter

logger = logging.getLogger("nova.integrations")

# The owner's Integrations page (login required)
router = APIRouter(prefix="/api/business/integrations", tags=["integrations (owner)"])
# Where Google sends the owner back after they allowed access (no login token: the signed `state` tells who it is)
public_router = APIRouter(prefix="/api/integrations", tags=["integrations (callbacks)"])

test_limiter = RateLimiter(5, window=600)
STATE_MINUTES = 10


class WebhookModel(BaseModel):
    """Body of PUT /api/business/integrations/webhook"""
    url: str = Field(max_length=500)


# GET /api/business/integrations - every integration: connected or not, account, the latest error
@router.get("")
def get_integrations(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return IntegrationsLogic(dal).overview(business_id)


# ---------- Google Calendar ----------

# POST /api/business/integrations/google/start - the Google page to open (the browser goes there)
@router.post("/google/start")
def start_google(business_id=Depends(get_business_id)):
    if not google.configured():
        raise HTTPException(status_code=503, detail="Google Calendar is not set up on this Nova server yet")
    state = jwt.encode({
        "business_id": business_id,
        "purpose": "google-calendar",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=STATE_MINUTES),
    }, _secret(), algorithm="HS256")
    return {"url": google.auth_url(state)}


def back_to_dashboard(result, detail=None):
    params = {"google": result}
    if detail:
        params["detail"] = detail[:200]
    return RedirectResponse(f"{AppConfig.frontend_url}/dashboard/integrations?{urlencode(params)}", status_code=303)


# GET /api/integrations/google/callback?code=...&state=... - Google sends the owner here
@public_router.get("/google/callback", include_in_schema=False)
def google_callback(state: str = "", code: str = "", error: str = Query("", max_length=100), dal=Depends(get_dal)):
    try:
        payload = jwt.decode(state, _secret(), algorithms=["HS256"])
        if payload.get("purpose") != "google-calendar":
            raise jwt.PyJWTError()
        business_id = int(payload["business_id"])
    except (jwt.PyJWTError, KeyError, ValueError):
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
