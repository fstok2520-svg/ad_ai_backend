import hashlib
from contextlib import asynccontextmanager
# جديد: استيراد datetime و timezone؛ ضفناه لنقارن تاريخ انتهاء الصلاحية مع الوقت الحالي UTC
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session
from database import Base, SessionLocal, engine
from models import FinancialAuditLog, ImageGenerationLog, PaletteAccess, User
from schemas import (
    FinancialAuditLogResponse,
    ImageGenerationLogResponse,
    ImageGenerationRequest,
    PaletteAccessResponse,
    UserCreate,
    UserResponse,
)
from uuid import uuid4
from ai_service import generate_image_file


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Ad Generation AI Backend", lifespan=lifespan)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(raw_password: str) -> str:
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


@app.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == payload.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="البريد الإلكتروني مسجل مسبقاً.",
        )

    new_user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post(
    "/users/{user_id}/palettes/{palette_name}",
    response_model=PaletteAccessResponse,
    status_code=status.HTTP_201_CREATED,
)
def grant_palette_access(
    user_id: str, palette_name: str, db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="المستخدم غير موجود.",
        )

    access = PaletteAccess(user_id=user.id, palette_name=palette_name)
    db.add(access)
    db.commit()
    db.refresh(access)
    return access


@app.post(
    "/users/{user_id}/generate-image",
    response_model=ImageGenerationLogResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_image(
    user_id: str, payload: ImageGenerationRequest, db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="المستخدم غير موجود.",
        )

    


    # جديد: فحص صلاحية الباليت؛ ضفناه لمنع استخدام باليت غير مفعّلة أو غير ممنوحة للمستخدم
    if payload.palette_name:
        access = (
            db.query(PaletteAccess)
            .filter(
                PaletteAccess.user_id == user.id,
                PaletteAccess.palette_name == payload.palette_name,
                PaletteAccess.is_active == True,
            )
            .first()
        )
        if not access:
            # 403 Forbidden: المستخدم معروف لكن ممنوع من استخدام هذه الباليت
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="لا تملك صلاحية استخدام هذه الباليت.",
            )

    # جديد: فحص تاريخ انتهاء الصلاحية؛ ضفناه لنرفض الباليت إذا انتهى وقتها
    if access.expires_at is not None:
        expires_at_utc = (
            access.expires_at
            if access.expires_at.tzinfo is not None
            else access.expires_at.replace(tzinfo=timezone.utc)
        )
        if expires_at_utc <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="انتهت صلاحية هذه الباليت.",
            )
# جديد: فحص كفاية الرصيد وخصم التكلفة؛ ضفناه ليكون للتوليد تكلفة حقيقية بدل الخصم الوهمي
    cost = 1
    if user.credits < cost:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="رصيدك غير كافٍ لتوليد الصورة.",
        )
                

        file_stem = uuid4().hex

        try:
            image_path = generate_image_file(
                prompt=payload.prompt,
                palette_name=payload.palette_name,
                file_stem=file_stem,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"فشل توليد الصورة من خدمة الذكاء الاصطناعي: {exc}",
            )
    # جديد: خصم النقاط من رصيد المستخدم قبل حفظ السجلات
            user.credits -= cost
            audit_log = FinancialAuditLog(
            user_id=user.id,
            amount=cost,
            balance_after=user.credits,
            reason=f"توليد صورة ({file_stem})",
        )
        db.add(audit_log)    
        log_entry = ImageGenerationLog(
            user_id=user.id,
            prompt=payload.prompt,
            palette_name=payload.palette_name,
            image_url=image_path,
            status="completed",
            )
        db.add(log_entry)
        db.commit()
        db.refresh(log_entry)
        return log_entry          

    