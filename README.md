# FinVault 🏦
### Financial Document Management with Semantic Analysis

FinVault is a production-ready REST API for managing financial documents — invoices, reports, and contracts — with AI-powered semantic search, Role-Based Access Control (RBAC), and JWT authentication. Built with FastAPI, SQLAlchemy, LangChain, and Qdrant.

---

## 🚀 Features

- **JWT Authentication** — Secure register/login with Bearer token protection
- **Role-Based Access Control (RBAC)** — Admin, Analyst, Auditor, and Client roles with granular permissions
- **Document Management** — Upload, retrieve, search, and delete financial documents
- **AI-Powered Semantic Search** — Vector embeddings stored in Qdrant for intelligent document retrieval
- **RAG Pipeline** — Full Retrieval-Augmented Generation pipeline with BM25 reranking
- **Reranking System** — Combines semantic (60%) + keyword BM25 (40%) scoring for precision results
- **Multi-format Support** — Handles `.txt`, `.pdf`, and `.docx` files
- **Auto-generated API Docs** — Interactive Swagger UI at `/docs`

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **API Framework** | FastAPI |
| **Database** | SQLAlchemy + SQLite (PostgreSQL ready) |
| **Authentication** | JWT via `python-jose` + `passlib[bcrypt]` |
| **Vector Database** | Qdrant |
| **Embeddings** | `sentence-transformers/all-MiniLM-L6-v2` (free, local) |
| **LLM Orchestration** | LangChain |
| **Reranking** | BM25 via `rank-bm25` |
| **Text Extraction** | PyMuPDF (PDF), python-docx (DOCX) |
| **Containerization** | Docker |

---

## 📁 Project Structure

```
finvault/
├── app/
│   ├── main.py               # FastAPI app factory + startup
│   ├── config.py             # Environment settings (pydantic-settings)
│   ├── database.py           # SQLAlchemy engine + session
│   ├── dependencies.py       # Shared DI (get_db)
│   ├── models/
│   │   ├── user.py           # User, Role, UserRole ORM models
│   │   └── document.py       # Document ORM model + DocumentType enum
│   ├── schemas/
│   │   ├── auth.py           # UserCreate, UserOut, Token schemas
│   │   └── roles.py          # RoleCreate, RoleOut, AssignRoleBody schemas
│   ├── api/v1/
│   │   ├── auth.py           # POST /auth/register, /auth/login
│   │   ├── roles.py          # POST /roles/create, /users/assign-role, GET /users/{id}/roles
│   │   ├── documents.py      # CRUD /documents/*
│   │   └── rag.py            # POST /rag/search, /rag/index-document, GET /rag/context
│   ├── core/
│   │   └── security.py       # JWT creation, password hashing, RBAC dependency
│   └── services/
│       └── semantic.py       # LangChain + Qdrant integration, reranking
├── .env                      # Environment variables (never commit this)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup & Installation

### Prerequisites
- Python 3.11+
- Docker Desktop

### 1. Clone the repository
```bash
git clone [https://github.com/your-username/finvault.git](https://github.com/Aayuu10/FinVault-FastAPI-Financial-Document-Management-with-Semantic-Analysis.git)
cd finvault
```

### 2. Create virtual environment
```bash
python3.11 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
```bash
cp .env.example .env
```
Edit `.env` with your values:
```env
DATABASE_URL=sqlite:///./finvault.db
SECRET_KEY=your-super-secret-key-minimum-32-characters
QDRANT_HOST=localhost
QDRANT_PORT=6333
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

### 5. Start Qdrant (Docker)
```bash
docker run -d -p 6333:6333 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

### 6. Run the server
```bash
uvicorn app.main:app --reload --port 8000
```

Visit **http://127.0.0.1:8000/docs** for the interactive API documentation.

---

## 📌 API Endpoints

### Auth
| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/auth/register` | Register a new user | Public |
| POST | `/auth/login` | Login and get JWT token | Public |

### Roles & Permissions
| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/roles/create` | Create a new role | Admin |
| POST | `/users/assign-role` | Assign role to user | Admin |
| GET | `/users/{id}/roles` | Get user roles | Any |
| GET | `/users/{id}/permissions` | Get user permissions | Any |

### Documents
| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/documents/upload` | Upload a financial document | Analyst+ |
| GET | `/documents` | List all documents | Any |
| GET | `/documents/{id}` | Get document details | Any |
| GET | `/documents/search` | Keyword search | Any |
| DELETE | `/documents/{id}` | Delete a document | Analyst+ |

### RAG & Semantic Search
| Method | Endpoint | Description | Auth |
|---|---|---|---|
| POST | `/rag/index-document` | Embed and store in Qdrant | Analyst+ |
| DELETE | `/rag/remove-document/{id}` | Remove embeddings | Analyst+ |
| POST | `/rag/search` | Semantic search with reranking | Any |
| GET | `/rag/context/{id}` | Get all chunks for a document | Any |

---

## 🔐 Roles & Permissions

| Role | Permissions |
|---|---|
| **Admin** | Full access to everything |
| **Analyst** | Upload, edit, view, delete documents |
| **Auditor** | View and review documents |
| **Client** | View documents only |

---

## 🤖 RAG Pipeline

```
User Query
    ↓
Embedding (sentence-transformers/all-MiniLM-L6-v2)
    ↓
Vector Search → Qdrant (Top 20 results)
    ↓
Reranking (Semantic 60% + BM25 40%)
    ↓
Top 5 Most Relevant Chunks
```

### Example Search Request
```bash
curl -X POST http://127.0.0.1:8000/rag/search \
  -H "Authorization: Bearer <your-token>" \
  -H "Content-Type: application/json" \
  -d '{"query": "financial risk related to high debt ratio", "top_k": 5}'
```

### Example Response
```json
{
  "query": "financial risk related to high debt ratio",
  "total": 3,
  "retrieval_pipeline": "embedding → vector_search(top20) → bm25_rerank(top5)",
  "results": [
    {
      "document_id": "uuid-here",
      "title": "Q3 Risk Assessment Report",
      "company_name": "FinCorp",
      "document_type": "report",
      "semantic_score": 0.8921,
      "bm25_score": 0.7634,
      "combined_score": 0.8408,
      "matched_excerpt": "The company maintains a debt-to-equity ratio of 2.3..."
    }
  ]
}
```

---

## 🧪 Quick Test Flow

```bash
# 1. Register
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"aayush","email":"a@b.com","password":"test1234"}'

# 2. Login → copy access_token
curl -X POST http://127.0.0.1:8000/auth/login \
  -d "username=aayush&password=test1234"

# Or just use http://127.0.0.1:8000/docs for interactive testing
```

---

## 🙈 .gitignore

```
venv/
__pycache__/
*.pyc
.env
finvault.db
qdrant_storage/
*.egg-info/
.DS_Store
```

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

## 👤 Author

**Aayush Koli**  
Data Scientist & AI/ML Engineer  
[GitHub](https://github.com/Aayuu10) · [LinkedIn](https://linkedin.com/in/your-profile)
