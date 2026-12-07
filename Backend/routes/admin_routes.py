from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from logic.admin_logic import AdminLogic
from utils.auth import get_admin_id
from utils.dal import get_dal

# The Nova platform admin panel. Only owners with is_admin = 1 (python make_admin.py <email>).
router = APIRouter(prefix="/api/admin", tags=["admin (Nova platform)"])


class BusinessActiveModel(BaseModel):
    """Body of PATCH /api/admin/businesses/{id}"""
    is_active: bool


def get_other_business(business_id, logic):
    """A business the admin may block or delete: it exists and is not an admin's own."""
    business = logic.get_business(business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    if business["is_admin"]:
        raise HTTPException(status_code=400, detail="An admin's business cannot be blocked or deleted")
    return business


# GET /api/admin/stats - totals of the platform
@router.get("/stats")
def get_stats(admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_stats()


# GET /api/admin/businesses - every business with its owner and usage
@router.get("/businesses")
def get_businesses(admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    return AdminLogic(dal).get_businesses()


# PATCH /api/admin/businesses/{id} - { is_active: false } blocks: chat off, owner logged out
@router.patch("/businesses/{business_id}")
def set_active(business_id: int, body: BusinessActiveModel, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    get_other_business(business_id, logic)
    logic.set_active(business_id, body.is_active)
    return {"id": business_id, "is_active": body.is_active}


# DELETE /api/admin/businesses/{id} - the owner, the business and all its data
@router.delete("/businesses/{business_id}", status_code=204)
def delete_business(business_id: int, admin_id=Depends(get_admin_id), dal=Depends(get_dal)):
    logic = AdminLogic(dal)
    business = get_other_business(business_id, logic)
    logic.delete_business(business["owner_id"])
