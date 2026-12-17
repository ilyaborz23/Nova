from datetime import datetime
from typing import Literal, Optional
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from logic.actions_logic import ActionsLogic
from logic.business_logic import BusinessLogic, SlugTakenError
from logic.chat_logic import ChatLogic
from logic.integrations_logic import IntegrationsLogic
from logic.knowledge_logic import KnowledgeLogic
from logic.product_logic import ProductImportError, ProductLogic, clean_product, embed_in_background
from logic.product_logic import parse_csv as parse_products_csv
from logic.usage_logic import UsageLogic
from logic.site_import_logic import ImportBusyError, SiteImportLogic
from logic.store_import_logic import StoreImportBusyError, StoreImportLogic
from models.business_models import BookingStatusModel, BusinessUpdateModel
from models.message_model import NewMessageModel
from services.store_service import NoCatalogError, StoreError, fetch_catalog
from services.notification_service import NotificationService, email_configured, whatsapp_configured
from services.site_reader import SiteReadError
from services.channel_service import ChannelService, ChannelWindowError
from services.meta_service import MetaError
from utils.app_config import AppConfig
from utils.auth import get_business_id
from utils.dal import get_dal
from utils.rate_limit import RateLimiter
from utils.text_tools import SUPPORTED_EXTENSIONS

# The owner's dashboard. Every route works only on the logged-in owner's business.
router = APIRouter(prefix="/api/business", tags=["business (owner)"])


# GET /api/business - the business settings
@router.get("")
def get_business(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return BusinessLogic(dal).get_business(business_id)


# GET /api/business/usage - customer chats started this month, the monthly limit, and all chats ever
@router.get("/usage")
def get_usage(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    usage = UsageLogic(dal).usage(BusinessLogic(dal).get_business(business_id))
    return {**usage, "total_conversations": ChatLogic(dal).count_conversations(business_id)}


# PUT /api/business - change settings (only the fields sent)
@router.put("")
def update_business(body: BusinessUpdateModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    fields = {k: (v.strip() if isinstance(v, str) else v)
              for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    # quick_replies stays a list of {label, url}: BusinessLogic stores it as JSON
    try:
        return BusinessLogic(dal).update_business(business_id, fields)
    except SlugTakenError:
        raise HTTPException(status_code=409, detail="This address is taken, choose another one")


# ---------- "Learn from your website" ----------

import_limiter = RateLimiter(5, window=3600, scope="business_routes.import_limiter")


class SiteImportModel(BaseModel):
    """Body of POST /api/business/site-import"""
    url: str = Field(max_length=500)
    goal: Optional[str] = Field(default=None, max_length=500)  # sign-up wizard: "What are you looking for?"


# POST /api/business/site-import - { url, goal? }: start reading the site (the browser then polls GET)
@router.post("/site-import", status_code=202)
def start_site_import(body: SiteImportModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    import_limiter.check(f"business-{business_id}", "Too many imports. Please try again in an hour.")
    try:
        return SiteImportLogic(dal).start(business_id, body.url, body.goal)
    except SiteReadError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except ImportBusyError:
        raise HTTPException(status_code=409, detail="Your site is being read right now. Please wait a minute.")


# GET /api/business/site-import - the latest import: status, step, progress (0-100), result or error; null if none
@router.get("/site-import")
def get_site_import(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return SiteImportLogic(dal).latest(business_id)


# ---------- notifications to the owner (new leads, bookings, customers asking for a person) ----------

test_limiter = RateLimiter(5, window=600, scope="business_routes.test_limiter")


# GET /api/business/notifications/channels - which channels this Nova server can send on
@router.get("/notifications/channels")
def notification_channels(business_id=Depends(get_business_id)):
    return {"email": email_configured(), "whatsapp": whatsapp_configured()}


# POST /api/business/notifications/test - a test message to the saved email / WhatsApp number
@router.post("/notifications/test")
def send_test_notification(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    test_limiter.check(f"business-{business_id}", "Too many tests. Please wait a few minutes.")
    return NotificationService().send_test(BusinessLogic(dal).get_business(business_id))


# ---------- widget icon ----------

MAX_AVATAR_BYTES = 512 * 1024

# The file's first bytes tell its real type (the browser's content type can lie).
# SVG is not allowed: it can carry scripts.
IMAGE_SIGNATURES = [
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
]


def detect_image_type(data):
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return next((kind for signature, kind in IMAGE_SIGNATURES if data.startswith(signature)), None)


# POST /api/business/avatar - the round icon of the chat button (multipart, field "file")
@router.post("/avatar")
def upload_avatar(file: UploadFile, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    data = file.file.read(MAX_AVATAR_BYTES + 1)
    if len(data) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=413, detail="The image is larger than 512 KB")
    content_type = detect_image_type(data)
    if not content_type:
        raise HTTPException(status_code=400, detail="Upload a PNG, JPEG, WEBP or GIF image")
    return BusinessLogic(dal).set_avatar(business_id, data, content_type)


@router.delete("/avatar")
def delete_avatar(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return BusinessLogic(dal).delete_avatar(business_id)


# ---------- knowledge base ----------

@router.get("/documents")
def get_documents(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return KnowledgeLogic(dal).get_documents(business_id)


# POST /api/business/documents - upload a .txt / .md / .pdf (multipart, field "file")
@router.post("/documents", status_code=201)
def upload_document(file: UploadFile, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    # A plain (sync) def: FastAPI runs it in a thread, so the slow embedding call does not block other requests
    if not (file.filename or "").lower().endswith(SUPPORTED_EXTENSIONS):
        raise HTTPException(status_code=400, detail=f"Upload a {', '.join(SUPPORTED_EXTENSIONS)} file")
    max_bytes = AppConfig.max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"The file is larger than {AppConfig.max_upload_mb} MB")
    try:
        return KnowledgeLogic(dal).add_document(business_id, file.filename, data)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Could not process the file: {err}")


# ---------- products ----------

class StoreImportModel(BaseModel):
    shop_url: str = Field(min_length=3, max_length=1000)


store_limiter = RateLimiter(10, window=3600, scope="business_routes.store_limiter")  # reading a whole store page by page


# GET /api/business/products?offset=0&limit=50 - { items, total }
@router.get("/products")
def get_products(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                 business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ProductLogic(dal).list(business_id, offset, limit)


def require_products(business_id, dal):
    """403 unless the business's plan (or free trial) has products in the chat."""
    if not BusinessLogic(dal).get_business(business_id)["features"]["products"]:
        raise HTTPException(status_code=403, detail=PRODUCTS_PLAN_ONLY)


PRODUCTS_PLAN_ONLY = "Products in the chat come with the Shop plan."


# POST /api/business/products/csv - the catalog from a CSV file (multipart, field "file"): { imported }
@router.post("/products/csv")
def upload_products(file: UploadFile, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    require_products(business_id, dal)
    max_bytes = AppConfig.max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"The file is larger than {AppConfig.max_upload_mb} MB")
    try:
        imported = ProductLogic(dal).replace(business_id, parse_products_csv(data), "csv")
    except ProductImportError as err:
        raise HTTPException(status_code=400, detail=str(err))
    embed_in_background(business_id)
    return {"imported": imported}


# POST /api/business/products/store - { shop_url }: the catalog of the business's Shopify or WooCommerce store;
# the chat can then add products to that store's cart. Prices are shown in the store's own currency.
# { imported, shop_url, platform, currency }
# Any other store: its product pages are read in the background, { job } (the browser then polls GET .../store/import).
# shop_url may then be up to 5 category pages separated by spaces, to take only those.
@router.post("/products/store")
def import_store(body: StoreImportModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    require_products(business_id, dal)
    imports = StoreImportLogic(dal)
    try:
        imports.check_free(business_id)
        try:
            store, platform, products, currency = fetch_catalog((body.shop_url.split() or [""])[0])
        except NoCatalogError as err:
            store_limiter.check(f"business-{business_id}", "Too many imports. Please try again in an hour.")
            return {"job": imports.start(business_id, body.shop_url, no_products=str(err) if "WordPress" in str(err) else None)}
        products = [p for p in map(clean_product, products) if p]
        imported = ProductLogic(dal).save_store(business_id, store, platform, products, currency)
    except StoreImportBusyError:
        raise HTTPException(status_code=409, detail="Your store is being read right now. Please wait.")
    except (StoreError, ProductImportError) as err:
        raise HTTPException(status_code=400, detail=str(err))
    embed_in_background(business_id)
    return {"imported": imported, "shop_url": store, "platform": platform, "currency": currency}


# GET /api/business/products/store/import - the latest page-by-page import: status (running / done / failed /
# cancelled), pages_done, pages_total, found, result { imported, unread, stopped, currency } or error; null if none
@router.get("/products/store/import")
def get_store_import(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return StoreImportLogic(dal).latest(business_id)


# DELETE /api/business/products/store/import - stop it (the products stay as they were)
@router.delete("/products/store/import", status_code=204)
def stop_store_import(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    StoreImportLogic(dal).cancel(business_id)


# DELETE /api/business/products/store - forget the store (its products and the cart button)
@router.delete("/products/store", status_code=204)
def disconnect_store(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    StoreImportLogic(dal).cancel(business_id)
    dal.execute("DELETE FROM products WHERE business_id = %s AND source != 'csv'", (business_id,))
    dal.execute("UPDATE businesses SET shop_url = NULL, shop_platform = NULL WHERE id = %s", (business_id,))


# DELETE /api/business/products/{id} - one product; DELETE /api/business/products - the whole catalog
@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    if not ProductLogic(dal).delete(business_id, product_id):
        raise HTTPException(status_code=404, detail="Product not found")


@router.delete("/products", status_code=204)
def delete_products(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    ProductLogic(dal).delete(business_id)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    if not KnowledgeLogic(dal).delete_document(business_id, document_id):
        raise HTTPException(status_code=404, detail="Document not found")


# ---------- what the bot collected ----------

@router.get("/leads")
def get_leads(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ActionsLogic(dal).get_leads(business_id)


@router.get("/bookings")
def get_bookings(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ActionsLogic(dal).get_bookings(business_id)


# PATCH /api/business/bookings/{id} - confirm or cancel. After a cancellation, `customer` says whether the customer
# was told: "sent" (WhatsApp / Instagram), "chat" (left in the site's chat), "none" (the owner should call), or null.
@router.patch("/bookings/{booking_id}")
def set_booking_status(booking_id: int, body: BookingStatusModel,
                       business_id=Depends(get_business_id), dal=Depends(get_dal)):
    actions = ActionsLogic(dal)
    booking = actions.get_booking(business_id, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    customer = None
    if body.status == "cancelled":
        if actions.cancel_booking(business_id, booking_id):
            business = BusinessLogic(dal).get_business(business_id)
            integrations = IntegrationsLogic(dal)
            integrations.cancel_calendar_event(business, booking_id)  # the time is free in Google Calendar and the CRM too
            integrations.send_webhook(business, "booking_cancelled", booking["conversation_id"], booking_id=booking_id,
                                      name=booking["name"], phone=booking["phone"], service=booking["service"],
                                      starts_at=booking["starts_at"], reason="cancelled by the business")
            if booking["starts_at"] > datetime.now(ZoneInfo(business["timezone"])).replace(tzinfo=None):
                customer = ChannelService(dal).tell_cancelled(business, booking)
    elif not actions.set_booking_status(business_id, booking_id, body.status):
        # The customer was told it is cancelled, and the time may be taken by now
        raise HTTPException(status_code=409, detail="A cancelled booking cannot be restored. Make a new one with the customer.")
    return {"id": booking_id, "status": body.status, "customer": customer}


# ---------- customers' conversations ----------

class ConversationUpdateModel(BaseModel):
    """The inbox's side panel: the customer's status and the team's notes (leave one out to keep it)."""
    status: Optional[Literal["new", "interested", "customer", "irrelevant"]] = None
    notes: Optional[str] = Field(default=None, max_length=5000)


# GET /api/business/conversations?offset=0&limit=50 - one page; the dashboard asks for more with offset
# &view=all|waiting|new|interested|customer|irrelevant (the inbox's tabs) &q=a name, a phone or a title
@router.get("/conversations")
def get_conversations(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                      view: Literal["all", "waiting", "new", "interested", "customer", "irrelevant"] = "all", q: str = Query("", max_length=100),
                      business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ChatLogic(dal).get_conversations(business_id, offset, limit, view, q)


# GET /api/business/conversations/counts - how many chats each inbox tab has
@router.get("/conversations/counts")
def get_conversation_counts(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ChatLogic(dal).count_views(business_id)


def get_own_conversation(business_id, conversation_id, logic):
    conversation = logic.get_conversation(business_id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


# GET /api/business/conversations/{id} - the side panel: status, notes, the customer's leads and bookings
@router.get("/conversations/{conversation_id}")
def get_conversation_details(conversation_id: str, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    details = ChatLogic(dal).get_details(business_id, conversation_id)
    if not details:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return details


# PATCH /api/business/conversations/{id} - {"status": "customer"} and / or {"notes": "..."}
@router.patch("/conversations/{conversation_id}")
def update_conversation(conversation_id: str, body: ConversationUpdateModel,
                        business_id=Depends(get_business_id), dal=Depends(get_dal)):
    logic = ChatLogic(dal)
    get_own_conversation(business_id, conversation_id, logic)
    return logic.update_conversation(business_id, conversation_id, body.status, body.notes)


# GET /api/business/conversations/{id}/messages?after={message id} - all messages, or only the newer ones
@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str, after: int = Query(0, ge=0),
                              business_id=Depends(get_business_id), dal=Depends(get_dal)):
    logic = ChatLogic(dal)
    get_own_conversation(business_id, conversation_id, logic)
    return logic.get_messages(conversation_id, after)


# ---------- human handoff: the owner answers the customer instead of the bot ----------

# POST /api/business/conversations/{id}/takeover - the bot stops answering, the owner writes
@router.post("/conversations/{conversation_id}/takeover")
def take_over(conversation_id: str, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    logic = ChatLogic(dal)
    get_own_conversation(business_id, conversation_id, logic)
    logic.hand_to_human(conversation_id, requested_by_customer=False)
    return logic.get_conversation(business_id, conversation_id)


# POST /api/business/conversations/{id}/release - give the conversation back to the bot
@router.post("/conversations/{conversation_id}/release")
def release(conversation_id: str, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    logic = ChatLogic(dal)
    get_own_conversation(business_id, conversation_id, logic)
    logic.hand_to_bot(conversation_id)
    return logic.get_conversation(business_id, conversation_id)


# POST /api/business/conversations/{id}/messages - the owner writes to the customer (takes the chat over)
@router.post("/conversations/{conversation_id}/messages", status_code=201)
def send_owner_message(conversation_id: str, message: NewMessageModel,
                       business_id=Depends(get_business_id), dal=Depends(get_dal)):
    logic = ChatLogic(dal)
    conversation = get_own_conversation(business_id, conversation_id, logic)
    text = message.content.strip()
    if conversation["channel"] != "site":
        # Sent first: a message that did not reach the customer must not look sent
        try:
            ChannelService(dal).send_owner_message(business_id, conversation, text)
        except ChannelWindowError:
            raise HTTPException(status_code=409, detail="More than 24 hours passed since the customer's last message. "
                                                        "Meta lets you answer only after they write again.")
        except MetaError as err:
            raise HTTPException(status_code=502, detail=str(err))
    return logic.add_owner_message(conversation_id, text)
