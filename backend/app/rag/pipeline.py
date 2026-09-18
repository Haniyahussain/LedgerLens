import os
import json
import re
import io
import threading
import http.server
import tempfile
from pathlib import Path
from typing import TypedDict, Literal
from dotenv import load_dotenv

import fitz  # pymupdf
from groq import Groq
from FlagEmbedding import BGEM3FlagModel, FlagReranker
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Filter, FieldCondition, MatchValue,
    SparseVector, Prefetch, FusionQuery, Fusion
)
from langgraph.graph import StateGraph, END

load_dotenv()

# ── config ────────────────────────────────────────────────────────────────────

COLLECTION_NAME = "nvidia_reports"
QDRANT_URL      = os.environ.get("QDRANT_URL", "http://localhost:6333")
GROQ_API_KEY    = os.environ.get("GROQ_API_KEY")
TOP_K           = 25       # retrieve more, reranker will trim
RERANK_TOP_K    = 15       # final chunks after reranking
BASE_DIR        = os.path.dirname(os.path.abspath(__file__))
PDF_FOLDER      = os.path.join(BASE_DIR, "NVIDIA_REPORTS")
HIGHLIGHTED_DIR = os.path.join(BASE_DIR, "NVIDIA_HIGHLIGHTED")
HTTP_PORT       = 8765

os.makedirs(HIGHLIGHTED_DIR, exist_ok=True)

# ── state schema ──────────────────────────────────────────────────────────────

class RAGState(TypedDict):
    query:            str
    ltm_context:      str
    query_type:       str
    years_needed:     list[int]
    hyde_query:       str
    retrieved_chunks: list[dict]
    reranked_chunks:  list[dict]
    pdf_link:         str
    answer:           str
    sources:          list[dict]

# ── simple HTTP server for highlighted PDFs ───────────────────────────────────

class _SilentHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def translate_path(self, path):
        # serve only from HIGHLIGHTED_DIR
        rel = path.lstrip("/")
        return os.path.join(os.path.abspath(HIGHLIGHTED_DIR), rel)

def start_pdf_server():
    server = http.server.HTTPServer(("localhost", HTTP_PORT), _SilentHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print(f"  [pdf-server] serving highlighted PDFs at http://localhost:{HTTP_PORT}/")

# ── query classifier ──────────────────────────────────────────────────────────

YEAR_PATTERN     = re.compile(r"\b(20\d{2})\b")
FY_SHORT_PATTERN = re.compile(r"\bfy(\d{2})\b", re.IGNORECASE)

def extract_years(query: str) -> list[int]:
    """
    Extract all year references from a query — both full (2021) and
    short fiscal year form (FY21, fy22). Only returns years in valid
    corpus range 2017-2026.
    """
    years = set()

    for y in YEAR_PATTERN.findall(query):
        year = int(y)
        if 2017 <= year <= 2026:
            years.add(year)

    for y in FY_SHORT_PATTERN.findall(query):
        year = 2000 + int(y)
        if 2017 <= year <= 2026:
            years.add(year)

    return sorted(years)


CROSS_KEYWORDS = [
    "compare", "comparison", "versus", "vs", "vs.",
    "difference between", "change from", "growth from",
    "trend", "over the years", "year over year", "yoy",
    "between", "across years", "historically", "evolution"
]

SPECIFIC_KEYWORDS = [
    "in 2017", "in 2018", "in 2019", "in 2020", "in 2021",
    "in 2022", "in 2023", "in 2024", "in 2025", "in 2026",
    "for 2017", "for 2018", "for 2019", "for 2020", "for 2021",
    "for 2022", "for 2023", "for 2024", "for 2025", "for 2026",
    "fiscal 2017", "fiscal 2018", "fiscal 2019", "fiscal 2020",
    "fiscal 2021", "fiscal 2022", "fiscal 2023", "fiscal 2024", "fiscal 2025", "fiscal 2026",
    "FY17", "FY18", "FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26",
]

TIMELINE_KEYWORDS = [
    "trend line", "timeline", "from 2017", "from 2018", "from 2019",
    "all the way", "through 2026", "through 2025", "through 2024",
    "over time", "history of", "progression", "journey",
    "since 2017", "since 2018", "since 2019", "since 2020",
    "across all years", "full history", "entire history",
    "from the beginning", "over the years",
]

IMPLICIT_RECENT = ["last year", "most recent", "latest report", "current year"]

ALL_YEARS = list(range(2017, 2026))

CLASSIFIER_PROMPT = """\
You are a query router for a financial RAG system covering NVIDIA annual reports from 2017 to 2026.

Classify the user query into exactly one type and extract the relevant years.

Types:
- "specific"  → query is about ONE specific year or fiscal year
- "cross"     → query compares or spans MULTIPLE specific years
- "general"   → no specific year mentioned, search all years

Rules:
- FY21=2021, FY22=2022, FY23=2023, FY24=2024, FY25=2025, FY26=2026
- If query says "entire decade" but asks about a specific concept in a specific year, use "specific" with that year
- If query mentions two or more years for comparison, use "cross" with exactly those years
- Only include years actually mentioned or strongly implied — do NOT default to all years
- Valid years: 2017 to 2026 only

Respond ONLY with valid JSON, no explanation:
{{"query_type": "specific|cross|general", "years": [2021, 2022]}}

User query: {query}"""


def classify_query_llm(query: str, groq_client: Groq) -> tuple[str, list[int]]:
    """LLM-based classifier — only called for ambiguous queries."""
    try:
        response = groq_client.chat.completions.create(
            model="meta-llama/llama-4-maverick-17b-128e-instruct",
            messages=[{"role": "user", "content": CLASSIFIER_PROMPT.format(query=query)}],
            temperature=0.0,
            max_completion_tokens=60,
        )
        raw = response.choices[0].message.content.strip()

        # strip markdown code fences if model wraps in ```json
        raw = re.sub(r"```(?:json)?|```", "", raw).strip()
        parsed = json.loads(raw)

        query_type = parsed.get("query_type", "general")
        years      = [int(y) for y in parsed.get("years", []) if 2017 <= int(y) <= 2026]

        # map "cross" back to your internal naming
        if query_type == "cross":
            query_type = "cross_question"
        elif query_type == "specific":
            query_type = "specific"
        else:
            query_type = "general"

        return query_type, sorted(years)

    except Exception as e:
        print(f"  [classifier_llm] failed: {e} — falling back to general")
        return "general", []


def classify_query(query: str, groq_client: Groq = None) -> tuple[str, list[int]]:
    """
    Hybrid classifier:
      - Fast keyword path for clear-cut cases (no LLM cost)
      - LLM fallback only for ambiguous queries where keyword matching
        would return wrong results (e.g. FY short forms, complex intent)
    """
    q           = query.lower().strip()
    years_found = extract_years(q)   # fixed: now catches FY21, FY22 etc.

    # ── high-confidence keyword cases — no LLM needed ────────────────────

    # 2+ explicit years + timeline keywords → full range cross question
    if len(years_found) >= 2 and any(kw in q for kw in TIMELINE_KEYWORDS):
        start = min(years_found)
        end   = max(years_found)
        return "cross_question", list(range(start, end + 1))

    # 2+ explicit years → cross question with exactly those years
    if len(years_found) >= 2:
        return "cross_question", years_found

    # 1 explicit year + no cross keywords → specific year
    if len(years_found) == 1 and not any(kw in q for kw in CROSS_KEYWORDS):
        return "specific", years_found

    # implicit recent reference → most recent year
    if any(kw in q for kw in IMPLICIT_RECENT):
        return "specific", [max(ALL_YEARS)]

    # ── ambiguous cases — use LLM if available ────────────────────────────
    # Triggers when:
    #   - 1 year found BUT cross keywords also present (compare X in 2021?)
    #   - 0 years found AND cross keywords present (compare revenue over time)
    #   - complex phrasing that keyword matching can't reliably handle
    #     (e.g. "industrial cake described in 2026" across decade phrasing)

    is_ambiguous = (
        (len(years_found) == 1 and any(kw in q for kw in CROSS_KEYWORDS)) or
        (len(years_found) == 0 and any(kw in q for kw in CROSS_KEYWORDS)) or
        (len(years_found) == 0 and not any(kw in q for kw in IMPLICIT_RECENT))
    )

    if is_ambiguous and groq_client is not None:
        print("  [classifier] ambiguous query — using LLM classifier...")
        return classify_query_llm(query, groq_client)

    # ── hard fallback — no LLM available or not ambiguous enough ─────────

    if any(kw in q for kw in CROSS_KEYWORDS):
        return "cross_question", years_found or ALL_YEARS

    return "general", []


# ── clients ───────────────────────────────────────────────────────────────────

def init_clients():
    print("Connecting to Groq...")
    groq_client = Groq(api_key=GROQ_API_KEY)

    print("Connecting to Qdrant...")
    qdrant_client = QdrantClient(url=QDRANT_URL)

    print("Loading BAAI/bge-m3 model...")
    embed_model = BGEM3FlagModel("BAAI/bge-m3", use_fp16=True, device="cpu")

    print("Loading BAAI/bge-reranker-v2-m3...")
    reranker = FlagReranker("BAAI/bge-reranker-v2-m3", use_fp16=True)

    print("All clients ready.\n")
    return groq_client, qdrant_client, embed_model, reranker


# ── embedding helper ──────────────────────────────────────────────────────────

def embed_query(model: BGEM3FlagModel, query: str) -> tuple[list[float], SparseVector]:
    output = model.encode(
        [query],
        return_dense=True,
        return_sparse=True,
        return_colbert_vecs=False,
    )
    dense       = output["dense_vecs"][0].tolist()
    sparse_dict = output["lexical_weights"][0]
    sparse      = SparseVector(
        indices=[int(k)   for k in sparse_dict.keys()],
        values =[float(v) for v in sparse_dict.values()],
    )
    return dense, sparse


# ── hybrid search helper ──────────────────────────────────────────────────────

def hybrid_search(
    qdrant_client: QdrantClient,
    dense:         list[float],
    sparse:        SparseVector,
    year_filter:   Filter | None = None,
    limit:         int = TOP_K,
) -> list[dict]:
    results = qdrant_client.query_points(
        collection_name=COLLECTION_NAME,
        prefetch=[
            Prefetch(query=dense,  using="dense",  limit=limit * 2),
            Prefetch(query=sparse, using="sparse", limit=limit * 2),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        limit=limit,
        query_filter=year_filter,
        with_payload=True,
    )
    return [
        {
            "content":     r.payload["content"],
            "year":        r.payload.get("year"),
            "source_file": r.payload.get("source_file"),
            "headings":    r.payload.get("headings", []),
            "heading":     r.payload.get("heading"),
            "provenance":  r.payload.get("provenance", []),
            "token_count": r.payload.get("token_count"),
            "score":       r.score,
        }
        for r in results.points
    ]


# ── visual grounding — highlight provenance bboxes in PDF ────────────────────

def highlight_chunks_in_pdf(chunks: list[dict]) -> str | None:
    """
    For each reranked chunk, open its source PDF, draw highlight rectangles
    on the specific pages/bboxes from provenance, and save a new PDF with
    only the relevant pages. Returns local filename served by HTTP server.
    """
    # group provenance by source_file
    file_provenance: dict[str, list[dict]] = {}
    for chunk in chunks:
        src = chunk.get("source_file")
        if not src:
            continue
        for prov in chunk.get("provenance", []):
            file_provenance.setdefault(src, []).append({
                "page_no": prov["page_no"],
                "bbox":    prov["bbox"],
                "heading": chunk.get("heading", ""),
            })

    if not file_provenance:
        return None

    # build one merged highlighted PDF across all source files
    merged_pdf = fitz.open()

    for source_file, provs in file_provenance.items():
        pdf_path = os.path.join(PDF_FOLDER, source_file)
        if not os.path.exists(pdf_path):
            print(f"  [visual-grounding] PDF not found: {pdf_path}")
            continue

        src_pdf = fitz.open(pdf_path)

        # collect unique pages needed (1-indexed in provenance)
        pages_needed = sorted(set(p["page_no"] for p in provs))

        for page_no in pages_needed:
            page_idx = page_no - 1  # fitz is 0-indexed
            if page_idx < 0 or page_idx >= len(src_pdf):
                continue

            page = src_pdf[page_idx]

            # get page dimensions for bbox coordinate conversion
            page_rect = page.rect
            page_h    = page_rect.height

            # highlight all provenance bboxes on this page
            for prov in provs:
                if prov["page_no"] != page_no:
                    continue

                b = prov["bbox"]

                # Docling bbox: origin bottom-left, y increases upward
                # PyMuPDF rect: origin top-left, y increases downward
                # conversion: fitz_y = page_height - docling_y
                x0 = b["l"]
                y0 = page_h - b["t"]   # docling t = top of box
                x1 = b["r"]
                y1 = page_h - b["b"]   # docling b = bottom of box

                rect = fitz.Rect(x0, y0, x1, y1)
                # yellow highlight
                page.draw_rect(rect, color=(1, 0.9, 0), fill=(1, 0.9, 0), fill_opacity=0.3)
                # orange border
                page.draw_rect(rect, color=(1, 0.5, 0), width=1.5)

            # insert this highlighted page into merged output
            merged_pdf.insert_pdf(src_pdf, from_page=page_idx, to_page=page_idx)

        src_pdf.close()

    if len(merged_pdf) == 0:
        merged_pdf.close()
        return None

    # save to HIGHLIGHTED_DIR
    out_filename = f"highlighted_{os.getpid()}.pdf"
    out_path     = os.path.join(HIGHLIGHTED_DIR, out_filename)
    merged_pdf.save(out_path)
    merged_pdf.close()

    return out_filename


# ── nodes ─────────────────────────────────────────────────────────────────────

def make_orchestrator_node(groq_client: Groq):
    def orchestrator_node(state: RAGState) -> dict:
        query_type, years_needed = classify_query(state["query"], groq_client)
        print(f"  [orchestrator] type={query_type}  years={years_needed}")
        return {"query_type": query_type, "years_needed": years_needed}
    return orchestrator_node


def make_hyde_node(groq_client: Groq):
    """
    HyDE: generate a hypothetical answer document, use it for embedding
    instead of the raw query — improves dense retrieval for financial queries.
    """
    def hyde_node(state: RAGState) -> dict:
        print("  [hyde_node] generating hypothetical document...")
        prompt = f"""You are a financial analyst. Write a short, factual paragraph 
(3-5 sentences) that would appear in an NVIDIA annual report and directly answers 
this question. Include specific financial terms, numbers if plausible, and 
segment names. Do NOT say 'I' or refer to yourself.

Question: {state['query']}

Hypothetical answer paragraph:"""

        response = groq_client.chat.completions.create(
            model="meta-llama/llama-4-maverick-17b-128e-instruct",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_completion_tokens=256,
        )
        hyde_query = response.choices[0].message.content.strip()
        print(f"  [hyde_node] hypothetical doc: {hyde_query[:80]}...")
        return {"hyde_query": hyde_query}
    return hyde_node


def make_general_node(qdrant_client: QdrantClient, embed_model: BGEM3FlagModel):
    def general_node(state: RAGState) -> dict:
        print("  [general_node] searching all years...")
        dense, sparse = embed_query(embed_model, state["hyde_query"])
        chunks        = hybrid_search(qdrant_client, dense, sparse, year_filter=None)
        print(f"  [general_node] retrieved {len(chunks)} chunks")
        return {"retrieved_chunks": chunks}
    return general_node


def make_specific_node(qdrant_client: QdrantClient, embed_model: BGEM3FlagModel):
    def specific_node(state: RAGState) -> dict:
        years = state["years_needed"]
        print(f"  [specific_node] filtering year={years}...")
        year_filter = None
        if years:
            year_filter = Filter(must=[
                FieldCondition(key="year", match=MatchValue(value=years[0]))
            ])
        dense, sparse = embed_query(embed_model, state["hyde_query"])
        chunks        = hybrid_search(qdrant_client, dense, sparse, year_filter=year_filter)
        print(f"  [specific_node] retrieved {len(chunks)} chunks")
        return {"retrieved_chunks": chunks}
    return specific_node


def make_cross_question_node(qdrant_client: QdrantClient, embed_model: BGEM3FlagModel):
    def cross_question_node(state: RAGState) -> dict:
        years = state["years_needed"]
        print(f"  [cross_question_node] searching years={years}...")
        dense, sparse = embed_query(embed_model, state["hyde_query"])
        all_chunks    = []
        per_year      = max(2, TOP_K // len(years)) if years else TOP_K
        for year in years:
            year_filter = Filter(must=[
                FieldCondition(key="year", match=MatchValue(value=year))
            ])
            chunks = hybrid_search(
                qdrant_client, dense, sparse,
                year_filter=year_filter,
                limit=per_year,
            )
            print(f"    year {year}: {len(chunks)} chunks")
            all_chunks.extend(chunks)
        return {"retrieved_chunks": all_chunks}
    return cross_question_node


def make_reranker_node(reranker: FlagReranker):
    def reranker_node(state: RAGState) -> dict:
        chunks = state["retrieved_chunks"]
        query  = state["query"]
        print(f"  [reranker_node] reranking {len(chunks)} chunks...")

        if not chunks:
            return {"reranked_chunks": []}

        # build (query, passage) pairs for reranker
        pairs  = [[query, c["content"]] for c in chunks]
        scores = reranker.compute_score(pairs)

        # attach reranker score and sort
        for chunk, score in zip(chunks, scores):
            chunk["rerank_score"] = float(score)

        reranked = sorted(chunks, key=lambda x: x["rerank_score"], reverse=True)
        top      = reranked[:RERANK_TOP_K]

        print(f"  [reranker_node] top {len(top)} chunks selected")
        for i, c in enumerate(top):
            print(f"    [{i+1}] score={c['rerank_score']:.3f} | "
                  f"year={c['year']} | heading={(c.get('heading') or '')[:50]}")

        return {"reranked_chunks": top}
    return reranker_node


def make_visual_grounding_node():
    def visual_grounding_node(state: RAGState) -> dict:
        print("  [visual_grounding_node] highlighting provenance in PDFs...")
        chunks   = state["reranked_chunks"]
        filename = highlight_chunks_in_pdf(chunks)

        if filename:
            pdf_link = f"http://localhost:{HTTP_PORT}/{filename}"
            print(f"  [visual_grounding_node] PDF link: {pdf_link}")
        else:
            pdf_link = ""
            print("  [visual_grounding_node] no provenance found — no PDF generated")

        return {"pdf_link": pdf_link}
    return visual_grounding_node


def make_generate_node(groq_client: Groq):
    def generate_node(state: RAGState) -> dict:
        print("  [generate_node] generating answer...")
        chunks      = state["reranked_chunks"]
        ltm_context = state.get("ltm_context", "")

        context_parts = []
        for i, chunk in enumerate(chunks):
            headings = chunk.get("headings") or []
            heading  = " > ".join(headings) if headings else "N/A"
            header   = f"[Source {i+1} | NVIDIA {chunk['year']} | {heading}]"
            context_parts.append(f"{header}\n{chunk['content']}")

        context = "\n\n---\n\n".join(context_parts)

        # inject LTM into system prompt if available
        user_profile = f"\n{ltm_context}\n" if ltm_context else ""

        prompt = f"""You are a financial analyst assistant specializing in 
NVIDIA annual reports.{user_profile}
Answer the question using ONLY the provided context chunks.
Be concise, structured, and precise with numbers.
If the context does not contain enough information, say so clearly.

Context:
{context}

Question: {state['query']}

Answer:"""

        response = groq_client.chat.completions.create(
            model="meta-llama/llama-4-maverick-17b-128e-instruct",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_completion_tokens=1024,
        )
        answer = response.choices[0].message.content.strip()
        return {"answer": answer}

    return generate_node


# ── routing ───────────────────────────────────────────────────────────────────

def route_query(state: RAGState) -> Literal["general_node", "specific_node", "cross_question_node"]:
    route_map = {
        "general":        "general_node",
        "specific":       "specific_node",
        "cross_question": "cross_question_node",
    }
    destination = route_map.get(state.get("query_type", "general"), "general_node")
    print(f"  [router] → {destination}")
    return destination


# ── build graph ───────────────────────────────────────────────────────────────

def build_rag_graph(groq_client, qdrant_client, embed_model, reranker):
    graph = StateGraph(RAGState)

    graph.add_node("orchestrator_node",    make_orchestrator_node(groq_client))
    graph.add_node("hyde_node",            make_hyde_node(groq_client))
    graph.add_node("general_node",         make_general_node(qdrant_client, embed_model))
    graph.add_node("specific_node",        make_specific_node(qdrant_client, embed_model))
    graph.add_node("cross_question_node",  make_cross_question_node(qdrant_client, embed_model))
    graph.add_node("reranker_node",        make_reranker_node(reranker))
    graph.add_node("visual_grounding_node", make_visual_grounding_node())
    graph.add_node("generate_node",        make_generate_node(groq_client))

    # orchestrator → hyde (always)
    graph.set_entry_point("orchestrator_node")
    graph.add_edge("orchestrator_node", "hyde_node")

    # hyde → routing
    graph.add_conditional_edges(
        "hyde_node",
        route_query,
        {
            "general_node":        "general_node",
            "specific_node":       "specific_node",
            "cross_question_node": "cross_question_node",
        }
    )

    # retrieval → reranker → visual grounding → generate
    graph.add_edge("general_node",        "reranker_node")
    graph.add_edge("specific_node",       "reranker_node")
    graph.add_edge("cross_question_node", "reranker_node")
    graph.add_edge("reranker_node",       "visual_grounding_node")
    graph.add_edge("visual_grounding_node", "generate_node")
    graph.add_edge("generate_node",       END)

    return graph.compile()


# ── chatbot loop ──────────────────────────────────────────────────────────────

def run_chatbot(rag_graph):
    print("\n" + "="*60)
    print("  NVIDIA Financial Reports RAG Assistant")
    print("  Type 'exit' or 'quit' to stop")
    print("="*60 + "\n")

    while True:
        try:
            query = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if not query:
            continue
        if query.lower() in {"exit", "quit", "bye"}:
            print("Goodbye!")
            break

        print()
        result = rag_graph.invoke({
            "query":            query,
            "query_type":       "",
            "years_needed":     [],
            "hyde_query":       "",
            "retrieved_chunks": [],
            "reranked_chunks":  [],
            "pdf_link":         "",
            "answer":           "",
            # "sources":          [],
        })

        print(f"\nAssistant: {result['answer']}\n")

        # if result.get("sources"):
        #     print("Sources:")
        #     for s in result["sources"]:
        #         print(f"  [{s['rank']}] {s['year']} | {s['heading']} "
        #               f"(score={s['rerank_score']})")

        if result.get("pdf_link"):
            print(f"\nVerify in PDF: {result['pdf_link']}")

        print("-" * 60)


# ── entry point ───────────────────────────────────────────────────────────────

# if __name__ == "__main__":
#     start_pdf_server()
#     groq_client, qdrant_client, embed_model, reranker = init_clients()
#     rag_graph = build_rag_graph(groq_client, qdrant_client, embed_model, reranker)
#     run_chatbot(rag_graph)