import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class UserRole(Base):
    __tablename__ = "user_roles"
    user_id = Column(String, ForeignKey("users.id"), primary_key=True)
    role_id = Column(String, ForeignKey("roles.id"), primary_key=True)

class User(Base):
    __tablename__ = "users"
    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username        = Column(String, unique=True, index=True, nullable=False)
    email           = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    company_name    = Column(String, nullable=True)
    created_at      = Column(DateTime, default=datetime.utcnow)
    roles           = relationship("Role", secondary="user_roles", back_populates="users")
    documents       = relationship("Document", back_populates="uploader")

class Role(Base):
    __tablename__ = "roles"
    id          = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name        = Column(String(50), unique=True, nullable=False)
    description = Column(String, nullable=True)
    permissions = Column(Text, nullable=True)   # e.g. "view_documents,upload_documents"
    users       = relationship("User", secondary="user_roles", back_populates="roles")