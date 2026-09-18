## Local Setup

### Prerequisites
- Docker Desktop
- Python 3.11+
- Node.js 18+
- uv package manager

### 1. Clone the repo
git clone https://github.com/Haniyahussain/LedgerLens.git
cd LedgerLens

### 2. Add your data folders (not in git)
- Place NVIDIA PDFs in NVIDIA_REPORTS/
- Place processed markdowns in NVIDIA_OUTPUTS/
- Place chunk JSONs in NVIDIA_CHUNKS/

### 3. Setup environment variables
cp .env.example .env
# Fill in your keys in .env

### 4. Start infrastructure
docker-compose up -d

### 5. Setup backend
cd backend
uv venv
uv sync
uv run python create_tables.py
uv run uvicorn app.main:app --reload

### 6. Setup frontend
cd frontend
npm install
npm run dev