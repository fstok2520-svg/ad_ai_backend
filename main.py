import hashlib
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, status
# جديد: استيراد CORSMiddleware للسماح لتطبيق Flutter بالاتصال بالسيرفر بدون حظر المتصفح
from fastapi.middleware.cors import CORSMiddleware
# جديد: استيراد StaticFiles لعرض الصور المحفوظة عبر روابط HTTP مباشرة للتطبيق
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from ai_service import generate_image_file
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Ad Generation AI Backend", lifespan=lifespan)

# جديد: تفعيل CORS للسماح للواجهات الأمامية (مثل Flutter Web/Mobile) بالتواصل مع الـ API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # أثناء التطوير نسمح بكل المصادر؛ لاحقاً نحدد دومين التطبيق فقط
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# جديد: التأكد من وجود مجلد الصور وربطه بمسار /generated_images ليعرضه التطبيق
IMAGES_DIR = "generated_images"
os.makedirs(IMAGES_DIR, exist_ok=True)
app.mount("/generated_images", StaticFiles(directory=IMAGES_DIR), name="generated_images")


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

    # تعديل: وضع فحص الصلاحية وتاريخ الانتهاء معاً داخل شرط وجود palette_name
    # حتى لا يضرب خطأ UnboundLocalError إذا أرسل المستخدم طلباً بدون باليت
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
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="لا تملك صلاحية استخدام هذه الباليت.",
            )

        # فحص تاريخ انتهاء الصلاحية بأمان بعد التأكد أن access موجود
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

    # فحص كفاية الرصيد قبل بدء التوليد
    cost = 1
    if user.credits < cost:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="رصيدك غير كافٍ لتوليد الصورة.",
        )

    # تعديل: تصحيح المسافات (Indentation) لجميع الأسطر التالية لتكون بمستوى واحد سليم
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

    # جديد: توحيد شكل مسار الصورة ليصبح رابط ويب نظيف يبدأ بـ /generated_images/
    # (يعالج مشكلة الشرطة المائلة العكسية \ في نظام Windows)
    normalized_path = image_path.replace("\\", "/")
    if not normalized_path.startswith("/"):
        normalized_path = f"/{normalized_path}"

    # خصم النقاط وتسجيل الحركة المالية
    user.credits -= cost
    audit_log = FinancialAuditLog(
        user_id=user.id,
        amount=cost,
        balance_after=user.credits,
        reason=f"توليد صورة ({file_stem})",
    )
    db.add(audit_log)

    # تسجيل عملية التوليد في قاعدة البيانات
    log_entry = ImageGenerationLog(
        user_id=user.id,
        prompt=payload.prompt,
        palette_name=payload.palette_name,
        image_url=normalized_path,
        status="completed",
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry