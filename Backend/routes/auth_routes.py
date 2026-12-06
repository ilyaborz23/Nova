from fastapi import APIRouter, Depends, HTTPException
from logic.business_logic import BusinessLogic, EmailTakenError
from models.business_models import LoginModel, RegisterModel
from utils.auth import create_token
from utils.dal import get_dal

router = APIRouter(prefix="/api/auth", tags=["auth"])


# POST /api/auth/register - a new owner and their business
@router.post("/register", status_code=201)
def register(body: RegisterModel, dal=Depends(get_dal)):
    try:
        owner_id, business = BusinessLogic(dal).register(body.email, body.password, body.business_name.strip())
    except EmailTakenError:
        raise HTTPException(status_code=409, detail="This email is already registered")
    return {"token": create_token(owner_id, business["id"]), "business": business}


# POST /api/auth/login
@router.post("/login")
def login(body: LoginModel, dal=Depends(get_dal)):
    result = BusinessLogic(dal).login(body.email, body.password)
    if not result:
        raise HTTPException(status_code=401, detail="Wrong email or password")
    owner_id, business = result
    return {"token": create_token(owner_id, business["id"]), "business": business}
