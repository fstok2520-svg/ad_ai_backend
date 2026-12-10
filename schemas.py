from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    is_active: bool
    # جديد: إظهار رصيد المستخدم الحالي في الاستجابة؛ ضفناه ليعرف المستخدم كم نقطة بقيت معه
    credits: int
    created_at: datetime


class PaletteAccessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    palette_name: str
    is_active: bool
    expires_at: Optional[datetime] = None
    created_at: datetime


class FinancialAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    amount: int = Field(..., ge=0)
    balance_after: int = Field(..., ge=0)
    reason: str
    created_at: datetime


class ImageGenerationRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=2000)
    palette_name: Optional[str] = Field(default=None, max_length=100)


class ImageGenerationLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    prompt: str
    palette_name: Optional[str] = None
    status: str
    created_at: datetime