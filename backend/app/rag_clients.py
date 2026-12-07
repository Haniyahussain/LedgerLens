"""
Global RAG client state — initialized once at app startup via lifespan.
Imported by any route that needs to invoke the RAG pipeline.
"""

import os
from dotenv import load_dotenv
from groq import Groq
from google import genai
from FlagEmbedding import BGEM3FlagModel, FlagReranker
from qdrant_client import QdrantClient

load_dotenv()

# Groq retires models regularly — change GROQ_MODEL in .env instead of the code
GROQ_MODEL = os.environ.get("GROQ_MODEL", "qwen/qwen3.8-27b")

# Final answer is generated with Gemini (bigger free limits); Groq is the fallback
ANSWER_MODEL          = os.environ.get("ANSWER_MODEL", "gemini-3.5-flash")
# tried when ANSWER_MODEL is overloaded — separate capacity on Google's side
ANSWER_FALLBACK_MODEL = os.environ.get("ANSWER_FALLBACK_MODEL", "gemini-2.5-flash")

groq_client:   Groq           = None
gemini_client: genai.Client   = None
qdrant_client: QdrantClient   = None
embed_model:   BGEM3FlagModel = None
reranker:      FlagReranker   = None
rag_graph                     = None