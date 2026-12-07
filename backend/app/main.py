import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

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
    from app.rag.pipeline import build_rag_graph
    import os

    rag_clients.groq_client   = Groq(api_key=os.environ.get("GROQ_API_KEY"))
    if os.environ.get("GEMINI_API_KEY"):
        from google import genai
        from google.genai import types
        # "busy" errors (503/429) are usually brief: retry up to 3 tries total (waits ~2s, ~4s),
        # then generate_node moves on to the next model
        rag_clients.gemini_client = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(
                timeout=60_000,
                retry_options=types.HttpRetryOptions(
                    attempts=3, initial_delay=2, max_delay=8, http_status_codes=[429, 500, 503, 504],
                ),
            ),
        )
    rag_clients.qdrant_client = QdrantClient(
        url=os.environ.get("QDRANT_URL", "http://localhost:6333"),
        api_key=os.environ.get("QDRANT_API_KEY") or None,
    )
    rag_clients.embed_model   = BGEM3FlagModel("BAAI/bge-m3", use_fp16=True, device="cpu")
    rag_clients.reranker      = FlagReranker("BAAI/bge-reranker-v2-m3", use_fp16=True)
    rag_clients.rag_graph     = build_rag_graph(
        rag_clients.groq_client,
        rag_clients.qdrant_client,
        rag_clients.embed_model,
        rag_clients.reranker,
    )

    print("All RAG clients ready.")

    yield  # app runs here

    # cleanup on shutdown (optional)
    print("Shutting down...")


app = FastAPI(title="LedgerLens API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    # comma-separated, e.g. "http://localhost:5173,https://ledgerlens.vercel.app"
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(sessions_router)
app.include_router(chat_router)

# highlighted PDFs from visual grounding — served on the same port as the API
from app.rag.pipeline import HIGHLIGHTED_DIR
app.mount("/pdf", StaticFiles(directory=HIGHLIGHTED_DIR), name="pdf")


@app.get("/")
def root():
    return {"message": "LedgerLens API is running"}