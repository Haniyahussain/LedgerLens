"""
Global RAG client state — initialized once at app startup via lifespan.
Imported by any route that needs to invoke the RAG pipeline.
"""

from groq import Groq
from FlagEmbedding import BGEM3FlagModel, FlagReranker
from qdrant_client import QdrantClient

groq_client:   Groq           = None
qdrant_client: QdrantClient   = None
embed_model:   BGEM3FlagModel = None
reranker:      FlagReranker   = None
rag_graph                     = None