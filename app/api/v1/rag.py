from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.security import require_permission
from app.services.semantic import (
    index_document, remove_document_vectors,
    semantic_search, rerank_results, get_document_context
)
from app.dependencies import get_db
from sqlalchemy.orm import Session
from app.models.document import Document

router = APIRouter(prefix="/rag", tags=["RAG & Semantic Search"])

# ── Request Schemas ───────────────────────────────────────────────────────
class IndexRequest(BaseModel):
    document_id: str

class SearchRequest(BaseModel):
    query: str
    document_type: Optional[str] = None
    top_k: int = 5

# ── Routes ────────────────────────────────────────────────────────────────
@router.post("/index-document", summary="Generate embeddings and store in Qdrant")
def index_document_route(
    body: IndexRequest,
    db: Session = Depends(get_db),
    _=Depends(require_permission("upload_documents"))
):
    """
    Triggers the full pipeline for a document already in the DB:
    Text → Chunking → Embeddings → Qdrant
    """
    doc = db.query(Document).filter(Document.id == body.document_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    if not doc.content_text:
        raise HTTPException(400, "Document has no extractable text content")

    chunks = index_document(
        document_id  = doc.id,
        title        = doc.title,
        company_name = doc.company_name,
        document_type= doc.document_type,
        uploaded_by  = doc.uploader.username if doc.uploader else "",
        text         = doc.content_text
    )
    return {
        "message":        "Document indexed successfully",
        "document_id":    doc.id,
        "title":          doc.title,
        "chunks_indexed": chunks
    }


@router.delete("/remove-document/{document_id}",
               summary="Remove document embeddings from Qdrant")
def remove_document_route(
    document_id: str,
    _=Depends(require_permission("delete_documents"))
):
    """Removes all vector embeddings for a document from Qdrant."""
    remove_document_vectors(document_id)
    return {"message": f"Embeddings removed for document_id={document_id}"}


@router.post("/search", summary="Semantic search with reranking")
def rag_search(
    body: SearchRequest,
    _=Depends(require_permission("view_documents"))
):
    """
    Full retrieval pipeline:
    Query → Embedding → Vector Search (top 20) → BM25 Reranking → Top 5

    Example body:
    {
      "query": "financial risk related to high debt ratio",
      "document_type": "report",
      "top_k": 5
    }
    """
    # Step 1: Vector search — get top 20 candidates
    raw_results = semantic_search(
        query         = body.query,
        document_type = body.document_type,
        top_k         = 20
    )

    if not raw_results:
        return {"query": body.query, "total": 0, "results": []}

    # Step 2: Rerank — BM25 + semantic combined score → top_k
    reranked = rerank_results(
        query       = body.query,
        raw_results = raw_results,
        top_n       = body.top_k
    )

    return {
        "query":            body.query,
        "total":            len(reranked),
        "retrieval_pipeline": "embedding → vector_search(top20) → bm25_rerank(top5)",
        "results":          reranked
    }


@router.get("/context/{document_id}",
            summary="Retrieve all chunks for a document in order")
def get_context(
    document_id: str,
    _=Depends(require_permission("view_documents"))
):
    """
    Returns all stored chunks for a document in sequential order.
    Useful for full document context reconstruction.
    """
    chunks = get_document_context(document_id)
    if not chunks:
        raise HTTPException(404, "No indexed content found for this document")
    return {
        "document_id":  document_id,
        "total_chunks": len(chunks),
        "chunks":       chunks
    }