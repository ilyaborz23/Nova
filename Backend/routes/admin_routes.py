from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from logic.admin_logic import AdminLogic
from logic.channel_logic import ChannelLogic, ChannelTakenError
from services import meta_service as meta
from utils.auth import get_admin_id
from services.ai_usage import usage_report
from utils.dal import get_dal

# The Nova platform admin panel. Only owners with is_admin = 1 (python make_admin.py <email>).
router = APIRouter(prefix="/api/admin", tags=["admin (Nova platform)"])


class BusinessActiveModel(BaseModel):
    """Body of PATCH /api/admin/businesses/{id}"""
    is_active: bool


class ChatLimitModel(BaseModel):
    """Body of PUT /api/admin/businesses/{id}/chat-limit. null = the plan's limit."""
    monthly_chat_limit: Optional[int] = Field(default=None, ge=0, le=1_000_000)


class FreeModel(BaseModel):
    """Body of PUT /api/admin/businesses/{id}/free"""
    is_free: bool


class PlanModel(BaseModel):
    """Body of PUT /api/admin/businesses/{id}/plan. trial_days: omit = keep the trial, 0 = end it, N = N days."""
    plan: Literal["social", "start", "business", "shop"]
    trial_days: Optional[int] = Field(default=None, ge=0, le=365)


class WhatsAppModel(BaseModel):
    """Body of PUT /api/admin/businesses/{id}/whatsapp: the values of Meta's "Try it out" page."""
    phone_number_id: str = Field(pattern=r"^[0-9]{5,30}$")
    account_id: str = Field(pattern=r"^[0-9]{5,30}$")
    token: str = Field(min_length=20, max_length=1000, pattern=r"^[A-Za-z0-9_|.-]+$")


def get_other_business(business_id, logic):
    """A business the admin may block or delete: it exists and is not an admin's own."""
    business = logic.get_business(business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    if business["is_admin"]:
        raise HTTPException(status_code=400, detail="An admin's business cannot be blocked or deleted")
    return business


@router.get("/ai-usage")
def get_ai_usage(days: Literal["1", "30"] = "30", admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return usage_report(dal, int(days))


# GET /api/admin/stats - totals of the platform
@router.get("/stats")
def get_stats(admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_stats()


# GET /api/admin/billing - what the plans bring in a month, and the free trials that end soon
@router.get("/billing")
def get_billing(admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_billing()


# GET /api/admin/businesses - every business with its owner and usage
@router.get("/businesses")
def get_businesses(admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_businesses()


# GET /api/admin/activity?days=30 - per-day counts of the whole platform (charts)
@router.get("/activity")
def get_activity(days: int = Query(30, ge=7, le=180), admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_activity(days)


# GET /api/admin/businesses/{id} - settings, documents, latest conversations and totals of one business
@router.get("/businesses/{business_id}")
def get_business(business_id: int, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    business = AdminLogic(dal).get_business_details(business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    return business


# GET /api/admin/businesses/{id}/activity?days=30 - per-day counts of one business
@router.get("/businesses/{business_id}/activity")
def get_business_activity(business_id: int, days: int = Query(30, ge=7, le=180),
                          admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    if not logic.get_business(business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    return logic.get_activity(days, business_id)


# GET /api/admin/businesses/{id}/conversations/{conversation_id}/messages - read one chat
@router.get("/businesses/{business_id}/conversations/{conversation_id}/messages")
def get_conversation_messages(business_id: int, conversation_id: str,
                              admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    messages = AdminLogic(dal).get_conversation_messages(business_id, conversation_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return messages


# PATCH /api/admin/businesses/{id} - { is_active: false } blocks: chat off, owner logged out
@router.patch("/businesses/{business_id}")
def set_active(business_id: int, body: BusinessActiveModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    get_other_business(business_id, logic)
    logic.set_active(business_id, body.is_active)
    return {"id": business_id, "is_active": body.is_active}


# PUT /api/admin/businesses/{id}/chat-limit - { monthly_chat_limit: 1000 } (null = the default)
@router.put("/businesses/{business_id}/chat-limit")
def set_chat_limit(business_id: int, body: ChatLimitModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    if not logic.get_business(business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    logic.set_chat_limit(business_id, body.monthly_chat_limit)
    return logic.get_business_details(business_id)


# PUT /api/admin/businesses/{id}/plan - { plan: "business", trial_days?: 14 } (until payments are built,
# the admin moves businesses between plans by hand)
@router.put("/businesses/{business_id}/plan")
def set_plan(business_id: int, body: PlanModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    if not logic.get_business(business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    logic.set_plan(business_id, body.plan, body.trial_days)
    return logic.get_business_details(business_id)


# PUT /api/admin/businesses/{id}/free - { is_free: true }: does not pay (Nova's own chat, a friend)
@router.put("/businesses/{business_id}/free")
def set_free(business_id: int, body: FreeModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    if not logic.get_business(business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    logic.set_free(business_id, body.is_free)
    return logic.get_business_details(business_id)


# GET /api/admin/businesses/{id}/whatsapp - connected or not, the number, the latest error
@router.get("/businesses/{business_id}/whatsapp")
def get_whatsapp(business_id: int, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return ChannelLogic(dal).overview(business_id)["whatsapp"]


# PUT /api/admin/businesses/{id}/whatsapp - connects a number by hand (until owners can do it in Meta's own window)
@router.put("/businesses/{business_id}/whatsapp")
def set_whatsapp(business_id: int, body: WhatsAppModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    if not AdminLogic(dal).get_business(business_id):
        raise HTTPException(status_code=404, detail="Business not found")
    logic = ChannelLogic(dal)
    try:
        if logic.taken(business_id, "whatsapp", body.phone_number_id):
            raise ChannelTakenError()
        number = meta.whatsapp_connect(body.phone_number_id, body.account_id, body.token)
        logic.save(business_id, "whatsapp", body.phone_number_id, number, body.token)
    except ChannelTakenError:
        raise HTTPException(status_code=409, detail="This number is already connected to another business")
    except meta.MetaError as err:
        raise HTTPException(status_code=400, detail=str(err))
    return logic.overview(business_id)["whatsapp"]


@router.delete("/businesses/{business_id}/whatsapp", status_code=204)
def delete_whatsapp(business_id: int, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    ChannelLogic(dal).delete(business_id, "whatsapp")


# DELETE /api/admin/businesses/{id} - the owner, the business and all its data
@router.delete("/businesses/{business_id}", status_code=204)
def delete_business(business_id: int, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    business = get_other_business(business_id, logic)
    logic.delete_business(business["owner_id"])
