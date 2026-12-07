# LedgerLens

**Ask questions about NVIDIA's annual reports and check every answer against the original page.**

LedgerLens is a RAG (retrieval-augmented generation) chat app over ten NVIDIA annual reports, FY2017 to FY2026. It answers in plain English and links to a PDF with the retrieved passages highlighted, so you can verify the number yourself.

[![Watch the LedgerLens demo](docs/demo-poster.png)](docs/ledgerlens_demo.mp4)

▶ **[Watch the demo (1:55)](docs/ledgerlens_demo.mp4)**

## The problem

The ten reports add up to 1,759 pages. Finding one figure means searching through tables and footnotes, and a general chatbot may give you a number without showing where it came from.

LedgerLens is for investors, financial analysts, students and researchers who need the number *and* its source.

## What it does

- **Answers from the reports only.** If the retrieved text doesn't contain the answer, it is told to say so instead of guessing.
- **Shows the evidence.** "Open highlighted PDF" opens the report pages it used, with the passages marked.
- **Compares years.** For example, Data Center revenue in FY2020 ($2,983 million) and FY2025 ($115,186 million).
- **Remembers the conversation.** Follow-up questions use the earlier messages.
- **Keeps going when a model is busy.** It tries a second Gemini model, then Groq.

| Answer | Highlighted source |
|---|---|
| ![LedgerLens answering a revenue question](docs/answer.png) | ![Highlighted revenue table in the report](docs/highlighted-pdf.png) |

## How it works

```mermaid
flowchart LR
    A[1 Question] --> B[2 Memory]
    B --> C[3 Year router]
    C --> D[4 HyDE]
    D --> E[5 Hybrid search]
    E --> F[6 Rerank]
    F --> G[7 Highlight]
    G --> H[8 Answer]
```

1. **Question:** small talk is answered directly; report questions continue.
2. **Memory:** detects follow-ups and adds the recent messages.
3. **Year router:** decides which fiscal years to search.
4. **HyDE:** drafts a hypothetical answer to search with.
5. **Hybrid search:** BGE-M3 dense and sparse vectors over 5,676 passages in Qdrant.
6. **Rerank:** `bge-reranker-v2-m3` keeps the best 15 passages.
7. **Highlight:** PyMuPDF marks those passages in the original PDF pages.
8. **Answer:** Gemini writes the answer from those passages, with Groq as the fallback.

### How the search index was built

The PDF reading, OCR, chart descriptions, passage splitting and embedding are in a separate repo: **[LedgerLens Data Pipeline](https://github.com/Haniyahussain/ledgerlens-data-pipeline)**.

## Evaluation

I tested LedgerLens by hand on 30 questions and checked the answers against the reports.

| Question type | Result |
|---|---|
| Direct | 10 of 10 correct |
| Complex (synonyms, cross-year, jargon) | 9 of 11 correct |
| Answer not in the reports | 8 of 8 correctly declined |
| Answer in the reports, but declined | 1 missed |
| **Total** | **27 of 30 correct, 0 made-up answers** |

In all three misses it said "I don't know" although the answer was in the reports. This is a small manual test, run on an earlier version that used a different answer model.

## Tech stack

| Part | Tools |
|---|---|
| Frontend | React, Vite, Tailwind CSS, Zustand |
| Backend | FastAPI, LangGraph, SQLAlchemy |
| Retrieval | Qdrant, BGE-M3, bge-reranker-v2-m3 |
| Models | Gemini, Groq |
| Storage | PostgreSQL (users, chats, long-term memory), Redis (recent messages) |
| PDF highlighting | PyMuPDF |

## Run it locally

**You need:** Docker Desktop, Python 3.13, [uv](https://docs.astral.sh/uv/), a current Node.js LTS release, and API keys for [Gemini](https://aistudio.google.com/) and [Groq](https://console.groq.com/).

> **Search index:** the app searches a Qdrant collection called `nvidia_reports`. Build it first with the [LedgerLens Data Pipeline](https://github.com/Haniyahussain/ledgerlens-data-pipeline).

### 1. Clone and install

```bash
git clone https://github.com/Haniyahussain/LedgerLens.git
cd LedgerLens
uv sync
```

### 2. Add the reports

Download the PDFs from the [LedgerLens dataset](https://huggingface.co/datasets/haniya122/ledgerlens-nvidia-reports) into `backend/app/rag/NVIDIA_REPORTS/`.

### 3. Start the databases

```bash
docker compose up -d
docker run -d --name ledgerlens_qdrant -p 6333:6333 -v qdrant_data:/qdrant/storage qdrant/qdrant
```

Skip the second command if you use Qdrant Cloud or already started Qdrant for the data pipeline.

### 4. Add your settings

```bash
cp .env.example .env
```

Fill in `GEMINI_API_KEY`, `GROQ_API_KEY` and a long random `SECRET_KEY`. For Qdrant Cloud, also set `QDRANT_URL` and `QDRANT_API_KEY`.

Set `DATABASE_URL` to match `docker-compose.yml`, which uses port 5433:

```
DATABASE_URL=postgresql://postgres:<POSTGRES_PASSWORD>@localhost:5433/annual_rag_db
```

### 5. Start the backend

```bash
cd backend
uv run python create_tables.py
uv run uvicorn app.main:app
```

> **Run `create_tables.py` only once.** It deletes all existing tables, including users and chats, before creating them again.

The first start downloads several GB of models.

### 6. Start the frontend

In a second terminal:

```bash
cd frontend-new
npm install
npm run dev
```

Open http://localhost:5173.

## Known limits

- Answers can take several minutes on a computer without a GPU. The waits in the demo are sped up.
- Follow-ups work best when they name the year: "in fiscal year 2024" rather than "the next year".
- It covers NVIDIA's FY2017 to FY2026 annual reports only.

## Author

Built by [Haniya Hussain](https://github.com/Haniyahussain).

Independent project. Not affiliated with NVIDIA. Not financial advice.
