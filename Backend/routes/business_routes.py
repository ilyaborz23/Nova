from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from logic.actions_logic import ActionsLogic
from logic.business_logic import BusinessLogic, SlugTakenError
from logic.chat_logic import ChatLogic
from logic.knowledge_logic import KnowledgeLogic
from models.business_models import BookingStatusModel, BusinessUpdateModel
from models.message_model import NewMessageModel
from utils.app_config import AppConfig
from utils.auth import get_business_id
from utils.dal import get_dal
from utils.text_tools import SUPPORTED_EXTENSIONS

# The owner's dashboard. Every route works only on the logged-in owner's business.
router = APIRouter(prefix="/api/business", tags=["business (owner)"])


# GET /api/business - the business settings
@router.get("")
def get_business(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return BusinessLogic(dal).get_business(business_id)


# PUT /api/business - change settings (only the fields sent)
@router.put("")
def update_business(body: BusinessUpdateModel, business_id=Depends(get_business_id), dal=Depends(get_dal)):
    fields = {k: (v.strip() if isinstance(v, str) else v)
              for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    try:
        return BusinessLogic(dal).update_business(business_id, fields)
    except SlugTakenError:
        raise HTTPException(status_code=409, detail="This address is taken, choose another one")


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


# PATCH /api/business/bookings/{id} - confirm or cancel
@router.patch("/bookings/{booking_id}")
def set_booking_status(booking_id: int, body: BookingStatusModel,
                       business_id=Depends(get_business_id), dal=Depends(get_dal)):
    if not ActionsLogic(dal).set_booking_status(business_id, booking_id, body.status):
        raise HTTPException(status_code=404, detail="Booking not found")
    return {"id": booking_id, "status": body.status}


# ---------- customers' conversations ----------

@router.get("/conversations")
def get_conversations(business_id=Depends(get_business_id), dal=Depends(get_dal)):
    return ChatLogic(dal).get_conversations(business_id)


def get_own_conversation(business_id, conversation_id, logic):
    conversation = logic.get_conversation(business_id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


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
    get_own_conversation(business_id, conversation_id, logic)
    return logic.add_owner_message(conversation_id, message.content.strip())
