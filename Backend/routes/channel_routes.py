import hmac
import json
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from services import meta_service as meta
from services.channel_service import receive
from utils.app_config import AppConfig
from utils.dal import get_dal

# Meta calls this address for every WhatsApp and Instagram message (no login: Meta's signature is checked)
router = APIRouter(prefix="/api/channels", tags=["channels (Meta)"])

MAX_BODY = 3_000_000


async def signed_body(request: Request):
    """FastAPI dependency: the raw body, only if Meta signed it."""
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY:
            raise HTTPException(status_code=413, detail="Too large")
    if not meta.valid_signature(body, request.headers.get("x-hub-signature-256")):
        raise HTTPException(status_code=403, detail="Wrong signature")
    return body


# GET /api/channels/meta/webhook - Meta checks once that the address is ours
@router.get("/meta/webhook")
def verify(mode: str = Query("", alias="hub.mode"), token: str = Query("", alias="hub.verify_token"),
           challenge: str = Query("", alias="hub.challenge", max_length=200)):
    expected = AppConfig.meta_verify_token
    if mode != "subscribe" or not expected or not hmac.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="Wrong verify token")
    return Response(content=challenge, media_type="text/plain")


# POST /api/channels/meta/webhook - new messages
@router.post("/meta/webhook")
def webhook(body: bytes = Depends(signed_body), dal=Depends(get_dal)):
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="Not JSON")
    if isinstance(payload, dict):
        receive(dal, payload)
    return {"ok": True}
