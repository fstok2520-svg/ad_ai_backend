import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    # جديد: رصيد النقاط للمستخدم؛ ضفناه ليكون لكل مستخدم رصيد أولي (10 نقاط) نخصم منه عند التوليد
    credits = Column(Integer, default=10, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # جديد: قيد على مستوى قاعدة البيانات يمنع أن يصبح رصيد المستخدم أقل من صفر حتى لو صار خطأ برمجي
    __table_args__ = (
        CheckConstraint("credits >= 0", name="check_user_credits_non_negative"),
    )

    palette_accesses = relationship(
        "PaletteAccess",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    financial_audit_logs = relationship(
        "FinancialAuditLog",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    image_generation_logs = relationship(
        "ImageGenerationLog",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class PaletteAccess(Base):
    __tablename__ = "palette_accesses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    palette_name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="palette_accesses")


class FinancialAuditLog(Base):
    __tablename__ = "financial_audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount = Column(Integer, nullable=False)
    balance_after = Column(Integer, nullable=False)
    reason = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint("amount >= 0", name="check_audit_amount_non_negative"),
        CheckConstraint(
            "balance_after >= 0",
            name="check_audit_balance_after_non_negative",
        ),
    )

    user = relationship("User", back_populates="financial_audit_logs")


class ImageGenerationLog(Base):
    __tablename__ = "image_generation_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prompt = Column(Text, nullable=False)
    palette_name = Column(String(100), nullable=True)
    status = Column(String(50), default="pending", nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="image_generation_logs")