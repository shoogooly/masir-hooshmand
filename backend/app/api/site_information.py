from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import roles
from app.db.session import get_db
from app.integration_service import get, set_value

router = APIRouter()
KEY = "public_site_information"


class SiteInformation(BaseModel):
    about: str = Field("", max_length=16000)
    footer: str = Field("", max_length=1000)
    address: str = Field("", max_length=500)
    phone: str = Field("", max_length=80)
    email: str = Field("", max_length=200)
    student_services: str = Field("", max_length=16000)
    advisor_services: str = Field("", max_length=16000)


@router.get("/public/site-information")
def read_info(db: Session = Depends(get_db)):
    return {"success": True, "data": SiteInformation.model_validate_json(get(db, KEY, "{}"))}


@router.put("/admin/site-information")
def save_info(payload: SiteInformation, user=Depends(roles("super_admin", "operations_admin")), db: Session = Depends(get_db)):
    set_value(db, KEY, payload.model_dump_json(), user.id)
    db.commit()
    return {"success": True, "data": payload}
