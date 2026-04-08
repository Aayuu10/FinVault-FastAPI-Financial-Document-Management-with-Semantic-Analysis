from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.dependencies import get_db
from app.models.document import Document, DocumentType
from app.core.security import require_permission

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload", status_code=201)
async def upload_document(
    title: str = Query(...),
    company_name: str = Query(None),
    document_type: DocumentType = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("upload_documents"))
):
    content = await file.read()
    content_text = None
    if file.filename and file.filename.endswith(".txt"):
        try: content_text = content.decode("utf-8")
        except: pass
    doc = Document(title=title, company_name=company_name,
                   document_type=document_type, filename=file.filename,
                   content_text=content_text, uploaded_by=current_user.id)
    db.add(doc); db.commit(); db.refresh(doc)
    return {"document_id": doc.id, "title": doc.title,
            "company_name": doc.company_name, "document_type": doc.document_type,
            "uploaded_by": current_user.username, "created_at": doc.created_at,
            "message": "Uploaded successfully"}

@router.get("")
def list_documents(
    document_type: Optional[DocumentType] = None,
    company_name: Optional[str] = None,
    skip: int = 0, limit: int = 20,
    db: Session = Depends(get_db),
    _=Depends(require_permission("view_documents"))
):
    q = db.query(Document)
    if document_type: q = q.filter(Document.document_type == document_type)
    if company_name:  q = q.filter(Document.company_name.ilike(f"%{company_name}%"))
    total = q.count()
    docs  = q.offset(skip).limit(limit).all()
    return {"total": total, "documents": [
        {"document_id": d.id, "title": d.title, "company_name": d.company_name,
         "document_type": d.document_type,
         "uploaded_by": d.uploader.username if d.uploader else d.uploaded_by,
         "created_at": d.created_at} for d in docs]}

@router.get("/search")
def search_documents(
    q: str = Query(...),
    document_type: Optional[DocumentType] = None,
    db: Session = Depends(get_db),
    _=Depends(require_permission("view_documents"))
):
    query = db.query(Document)
    if document_type: query = query.filter(Document.document_type == document_type)
    results, matched, ql = query.all(), [], q.lower()
    for d in results:
        score = 0
        if ql in (d.title or "").lower():         score += 3
        if ql in (d.company_name or "").lower():   score += 2
        if d.content_text and ql in d.content_text.lower(): score += 1
        if score > 0:
            matched.append({"document_id": d.id, "title": d.title,
                             "company_name": d.company_name, "document_type": d.document_type,
                             "relevance_score": score})
    matched.sort(key=lambda x: x["relevance_score"], reverse=True)
    return {"query": q, "total": len(matched), "results": matched}

@router.get("/{document_id}")
def get_document(document_id: str, db: Session = Depends(get_db),
                 _=Depends(require_permission("view_documents"))):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc: raise HTTPException(404, "Document not found")
    return {"document_id": doc.id, "title": doc.title, "company_name": doc.company_name,
            "document_type": doc.document_type, "filename": doc.filename,
            "uploaded_by": doc.uploader.username if doc.uploader else doc.uploaded_by,
            "created_at": doc.created_at,
            "content_preview": (doc.content_text[:500] + "...") if doc.content_text else None}

@router.delete("/{document_id}")
def delete_document(document_id: str, db: Session = Depends(get_db),
                    _=Depends(require_permission("delete_documents"))):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc: raise HTTPException(404, "Document not found")
    db.delete(doc); db.commit()
    return {"message": f"Document '{doc.title}' deleted successfully"}