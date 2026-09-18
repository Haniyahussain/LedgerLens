from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.sessions.router import router as sessions_router
from app.chat.router import router as chat_router
from app import rag_clients


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs once at startup — initialize all heavy RAG clients here
    so they are reused across every request instead of reloaded each time.
    """
    print("Initializing RAG clients...")

    from groq import Groq
    from FlagEmbedding import BGEM3FlagModel, FlagReranker
    from qdrant_client import QdrantClient
    from app.rag.pipeline import build_rag_graph, start_pdf_server
    import os

    rag_clients.groq_client   = Groq(api_key=os.environ.get("GROQ_API_KEY"))
    rag_clients.qdrant_client = QdrantClient(url=os.environ.get("QDRANT_URL", "http://localhost:6333"))
    rag_clients.embed_model   = BGEM3FlagModel("BAAI/bge-m3", use_fp16=True, device="cpu")
    rag_clients.reranker      = FlagReranker("BAAI/bge-reranker-v2-m3", use_fp16=True)
    rag_clients.rag_graph     = build_rag_graph(
        rag_clients.groq_client,
        rag_clients.qdrant_client,
        rag_clients.embed_model,
        rag_clients.reranker,
    )

    start_pdf_server()
    print("All RAG clients ready.")

    yield  # app runs here

    # cleanup on shutdown (optional)
    print("Shutting down...")


app = FastAPI(title="LedgerLens API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(sessions_router)
app.include_router(chat_router)


@app.get("/")
def root():
    return {"message": "LedgerLens API is running"}