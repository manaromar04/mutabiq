"""Database tables (matches the ERD in Chapter 4).

PostgreSQL (Neon) in production through DATABASE_URL; a local SQLite file otherwise.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text,
                        create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

URL = os.environ.get("DATABASE_URL", "sqlite:///mutabiq.db")
if URL.startswith("postgres://"):
    URL = URL.replace("postgres://", "postgresql+psycopg://", 1)
elif URL.startswith("postgresql://"):
    URL = URL.replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(URL, pool_pre_ping=True, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Business(Base):
    __tablename__ = "businesses"
    id: Mapped[int] = mapped_column(primary_key=True)
    legal_name: Mapped[str] = mapped_column(String(200))
    legal_name_ar: Mapped[str] = mapped_column(String(200), default="")
    trn: Mapped[str] = mapped_column(String(20))
    trade_license: Mapped[str] = mapped_column(String(50), default="")
    iban: Mapped[str] = mapped_column(String(40), default="")
    emirate: Mapped[str] = mapped_column(String(5), default="DXB")
    street: Mapped[str] = mapped_column(String(200), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    default_payment_terms: Mapped[str] = mapped_column(String(40), default="Due on receipt")
    products: Mapped[list["Product"]] = relationship(order_by="Product.name")

    def profile(self) -> dict:
        return {"trn": self.trn, "trade_license": self.trade_license, "iban": self.iban, "emirate": self.emirate,
                "legal_name_en": self.legal_name, "default_payment_terms": self.default_payment_terms,
                "street": self.street, "city": self.city,
                "products": [{"name": p.name, "name_ar": p.name_ar, "kind": p.kind, "code": p.code} for p in self.products]}


class Product(Base):
    """The business's product and service list: the HS code or service code of each item, entered once."""
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    name: Mapped[str] = mapped_column(String(200))
    name_ar: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(1), default="G")      # G goods, S services
    code: Mapped[str] = mapped_column(String(20))                   # HS code for goods, service code for services


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))  # owner, reviewer, admin


class Partner(Base):
    __tablename__ = "partners"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    name_key: Mapped[str] = mapped_column(String(200))
    legal_name: Mapped[str] = mapped_column(String(200))
    trn: Mapped[str] = mapped_column(String(20), default="")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    filename: Mapped[str] = mapped_column(String(200))
    file_type: Mapped[str] = mapped_column(String(10))
    content_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued, processing, done, failed
    error: Mapped[str] = mapped_column(Text, default="")
    invoice: Mapped["InvoiceRow"] = relationship(back_populates="document", uselist=False)


class InvoiceRow(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), nullable=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), nullable=True)
    invoice_number: Mapped[str] = mapped_column(String(60))
    type_code: Mapped[str] = mapped_column(String(3))
    issue_date: Mapped[str] = mapped_column(String(10))
    buyer_name: Mapped[str] = mapped_column(String(200))
    total_incl_vat: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20))  # approved, needs_review, rejected
    data: Mapped[dict] = mapped_column(JSON)          # the canonical invoice (app.models.Invoice)
    extractor: Mapped[str] = mapped_column(String(60), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    document: Mapped[Document] = relationship(back_populates="invoice")
    fields: Mapped[list["ExtractedField"]] = relationship(cascade="all, delete-orphan")
    results: Mapped[list["ValidationResult"]] = relationship(cascade="all, delete-orphan")
    anomalies: Mapped[list["AnomalyRow"]] = relationship(cascade="all, delete-orphan")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    field_name: Mapped[str] = mapped_column(String(60))
    extracted_value: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    final_value: Mapped[str] = mapped_column(Text, default="")


class ValidationResult(Base):
    __tablename__ = "validation_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    source: Mapped[str] = mapped_column(String(20))   # official or uae
    rule_id: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10))
    field: Mapped[str] = mapped_column(String(60), default="")
    message: Mapped[str] = mapped_column(Text)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AnomalyRow(Base):
    __tablename__ = "anomalies"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    type: Mapped[str] = mapped_column(String(30))
    score: Mapped[float] = mapped_column(Float)
    message: Mapped[str] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    field_name: Mapped[str] = mapped_column(String(60))
    old_value: Mapped[str] = mapped_column(Text)
    new_value: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class XmlExport(Base):
    __tablename__ = "xml_exports"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    xml: Mapped[str] = mapped_column(Text)
    spec_version: Mapped[str] = mapped_column(String(20), default="PINT AE 1.0.4")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int] = mapped_column(Integer, nullable=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str] = mapped_column(Text, default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


def init_db():
    """Create tables. In demo mode, rebuild them if an older version of the schema is found."""
    from sqlalchemy import inspect
    insp = inspect(engine)
    if os.environ.get("MUTABIQ_DEMO", "1") == "1" and insp.has_table("businesses"):
        cols = {c["name"] for c in insp.get_columns("businesses")}
        if "street" not in cols:
            Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
