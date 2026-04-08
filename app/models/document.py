import uuid, enum
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Enum as SAEnum
from sqlalchemy.orm import relationship
from app.database import Base

class DocumentType(str, enum.Enum):
    invoice  = "invoice"
    report   = "report"
    contract = "contract"

class Document(Base):
    __tablename__ = "documents"
    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title         = Column(String, nullable=False)
    company_name  = Column(String, nullable=True)
    document_type = Column(SAEnum(DocumentType), nullable=False)
    filename      = Column(String, nullable=True)
    content_text  = Column(Text, nullable=True)
    uploaded_by   = Column(String, ForeignKey("users.id"), nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)
    uploader      = relationship("User", back_populates="documents")