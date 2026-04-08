from typing import List, Dict, Any, Optional
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document as LCDocument
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, Filter, FieldCondition, MatchValue

from app.config import settings

# ── Config ────────────────────────────────────────────────────────────────
COLLECTION_NAME = "finvault_documents"
EMBEDDING_DIM   = 384
CHUNK_SIZE      = 500
CHUNK_OVERLAP   = 100

# ── Clients ───────────────────────────────────────────────────────────────
qdrant_client = QdrantClient(
    host=settings.QDRANT_HOST,
    port=settings.QDRANT_PORT
)

# Primary embedding model — financial-aware sentence transformer
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True}
)

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", ", ", " ", ""]
)

# ── Collection Setup ──────────────────────────────────────────────────────
def ensure_collection():
    existing = [c.name for c in qdrant_client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=EMBEDDING_DIM,
                distance=Distance.COSINE
            )
        )

# ── Text Extraction ───────────────────────────────────────────────────────
def extract_text(file_bytes: bytes, filename: str) -> str:
    """
    Extract text from .txt / .pdf / .docx files.
    Pipeline: raw bytes → plain text string
    """
    ext = Path(filename).suffix.lower()

    if ext == ".txt":
        return file_bytes.decode("utf-8", errors="ignore")

    elif ext == ".pdf":
        try:
            import fitz
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            return "\n".join(page.get_text() for page in doc)
        except Exception as e:
            print(f"[PDF Error] {e}")
            return ""

    elif ext in (".docx", ".doc"):
        try:
            import docx
            from io import BytesIO
            doc = docx.Document(BytesIO(file_bytes))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception as e:
            print(f"[DOCX Error] {e}")
            return ""

    return ""

# ── Indexing ──────────────────────────────────────────────────────────────
def index_document(
    document_id: str,
    title: str,
    company_name: Optional[str],
    document_type: str,
    uploaded_by: str,
    text: str
) -> int:
    """
    Full pipeline: Text → Chunks → Embeddings → Qdrant
    Returns number of chunks stored.
    """
    if not text or not text.strip():
        return 0

    ensure_collection()

    # 1. Split into semantic chunks
    chunks = text_splitter.split_text(text)

    # 2. Attach metadata to each chunk
    lc_docs = [
        LCDocument(
            page_content=chunk,
            metadata={
                "document_id":   document_id,
                "title":         title,
                "company_name":  company_name or "",
                "document_type": document_type,
                "uploaded_by":   uploaded_by,
                "chunk_index":   i,
                "total_chunks":  len(chunks)
            }
        )
        for i, chunk in enumerate(chunks)
    ]

    # 3. Generate embeddings + upsert into Qdrant
    vectorstore = QdrantVectorStore(
        client=qdrant_client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings
    )
    vectorstore.add_documents(lc_docs)

    print(f"[Indexed] '{title}' → {len(chunks)} chunks stored in Qdrant")
    return len(chunks)


def remove_document_vectors(document_id: str) -> None:
    """
    Remove all Qdrant vectors for a given document_id.
    Called when document is deleted from DB.
    """
    try:
        ensure_collection()
        qdrant_client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(
                must=[FieldCondition(
                    key="metadata.document_id",
                    match=MatchValue(value=document_id)
                )]
            )
        )
        print(f"[Removed] Vectors for document_id={document_id}")
    except Exception as e:
        print(f"[Qdrant Delete Error] {e}")

# ── Semantic Search ───────────────────────────────────────────────────────
def semantic_search(
    query: str,
    document_type: Optional[str] = None,
    top_k: int = 20
) -> List[Dict[str, Any]]:
    """
    Step 1 of retrieval pipeline:
    Query → Embedding → Qdrant cosine similarity → Top 20 raw chunks
    """
    ensure_collection()

    vectorstore = QdrantVectorStore(
        client=qdrant_client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings
    )

    search_kwargs: Dict[str, Any] = {"k": top_k}

    if document_type:
        search_kwargs["filter"] = Filter(
            must=[FieldCondition(
                key="metadata.document_type",
                match=MatchValue(value=document_type)
            )]
        )

    results = vectorstore.similarity_search_with_score(query, **search_kwargs)
    return results


# ── Reranking ─────────────────────────────────────────────────────────────
def rerank_results(
    query: str,
    raw_results: list,
    top_n: int = 5
) -> List[Dict[str, Any]]:
    """
    Step 2 of retrieval pipeline — BM25 reranking:
    Top 20 vector results → BM25 keyword scoring → Combined score → Top 5

    Combines:
    - Semantic score  (vector cosine similarity)  weight: 0.6
    - BM25 score      (keyword relevance)          weight: 0.4
    """
    from rank_bm25 import BM25Okapi

    if not raw_results:
        return []

    # Extract chunks and scores from Qdrant results
    chunks = [doc.page_content for doc, _ in raw_results]
    semantic_scores = [float(score) for _, score in raw_results]
    metadatas = [doc.metadata for doc, _ in raw_results]

    # BM25 on tokenized chunks
    tokenized_chunks = [chunk.lower().split() for chunk in chunks]
    tokenized_query  = query.lower().split()

    bm25 = BM25Okapi(tokenized_chunks)
    bm25_scores = bm25.get_scores(tokenized_query).tolist()

    # Normalize both score arrays to [0, 1]
    def normalize(scores):
        min_s, max_s = min(scores), max(scores)
        if max_s == min_s:
            return [1.0] * len(scores)
        return [(s - min_s) / (max_s - min_s) for s in scores]

    norm_semantic = normalize(semantic_scores)
    norm_bm25     = normalize(bm25_scores)

    # Combine scores with weights
    combined = [
        (0.6 * sem) + (0.4 * bm)
        for sem, bm in zip(norm_semantic, norm_bm25)
    ]

    # Sort by combined score descending
    ranked = sorted(
        range(len(combined)),
        key=lambda i: combined[i],
        reverse=True
    )

    # De-duplicate by document_id, return top_n
    seen, output = set(), []
    for idx in ranked:
        doc_id = metadatas[idx].get("document_id")
        if doc_id not in seen:
            seen.add(doc_id)
            output.append({
                "document_id":     doc_id,
                "title":           metadatas[idx].get("title"),
                "company_name":    metadatas[idx].get("company_name"),
                "document_type":   metadatas[idx].get("document_type"),
                "uploaded_by":     metadatas[idx].get("uploaded_by"),
                "chunk_index":     metadatas[idx].get("chunk_index"),
                "semantic_score":  round(norm_semantic[idx], 4),
                "bm25_score":      round(norm_bm25[idx], 4),
                "combined_score":  round(combined[idx], 4),
                "matched_excerpt": chunks[idx][:400]
            })
        if len(output) >= top_n:
            break

    return output


def get_document_context(document_id: str) -> List[Dict[str, Any]]:
    """
    Retrieve ALL stored chunks for a specific document in order.
    Used by GET /rag/context/{document_id}
    """
    ensure_collection()
    results, offset = [], None

    while True:
        response = qdrant_client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=Filter(
                must=[FieldCondition(
                    key="metadata.document_id",
                    match=MatchValue(value=document_id)
                )]
            ),
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )
        points, next_offset = response
        for point in points:
            payload = point.payload or {}
            meta    = payload.get("metadata", {})
            results.append({
                "chunk_index":   meta.get("chunk_index", 0),
                "total_chunks":  meta.get("total_chunks", 0),
                "content":       payload.get("page_content", ""),
                "document_id":   meta.get("document_id"),
                "title":         meta.get("title"),
                "document_type": meta.get("document_type"),
            })
        if next_offset is None:
            break
        offset = next_offset

    results.sort(key=lambda x: x["chunk_index"])
    return results