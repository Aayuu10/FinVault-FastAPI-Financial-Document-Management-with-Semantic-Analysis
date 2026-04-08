from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine, SessionLocal
from app.models.user import User, Role, UserRole
from app.models.document import Document
from app.api.v1 import auth, roles, documents, rag


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="FinVault – Financial Document Management API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(auth.router)
app.include_router(roles.router)
app.include_router(documents.router)
app.include_router(rag.router)

@app.on_event("startup")
def seed_roles():
    db = SessionLocal()
    try:
        defaults = [
            {
                "name": "admin",
                "description": "Full access",
                "permissions": "full_access,upload_documents,view_documents,delete_documents,edit_documents,review_documents"
            },
            {
                "name": "analyst",
                "description": "Upload and edit",
                "permissions": "upload_documents,view_documents,edit_documents,delete_documents"
            },
            {
                "name": "auditor",
                "description": "Review only",
                "permissions": "view_documents,review_documents"
            },
            {
                "name": "client",
                "description": "View only",
                "permissions": "view_documents"
            },
        ]
        for r in defaults:
            if not db.query(Role).filter(Role.name == r["name"]).first():
                db.add(Role(**r))
        db.commit()
    finally:
        db.close()