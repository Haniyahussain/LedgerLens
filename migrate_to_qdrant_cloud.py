"""
Copy the local Qdrant collection to Qdrant Cloud.

Reads from QDRANT_URL (local, default http://localhost:6333) and writes to
QDRANT_CLOUD_URL using QDRANT_CLOUD_API_KEY, both taken from .env.

Copies dense + sparse vectors, payloads and payload indexes, then compares
point counts. Safe to re-run: points are upserted by id.

Usage:  uv run python migrate_to_qdrant_cloud.py [--recreate]
"""

import os
import sys

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import PayloadSchemaType, PointStruct

load_dotenv()

COLLECTION = "nvidia_reports"
BATCH_SIZE = 64

LOCAL_URL  = os.environ.get("QDRANT_URL", "http://localhost:6333")
CLOUD_URL  = os.environ.get("QDRANT_CLOUD_URL")
CLOUD_KEY  = os.environ.get("QDRANT_CLOUD_API_KEY")

if not CLOUD_URL or not CLOUD_KEY:
    sys.exit("Set QDRANT_CLOUD_URL and QDRANT_CLOUD_API_KEY in .env first.")
if "localhost" not in LOCAL_URL and "127.0.0.1" not in LOCAL_URL:
    sys.exit(f"QDRANT_URL should point at your local Qdrant, got {LOCAL_URL}")

local = QdrantClient(url=LOCAL_URL)
cloud = QdrantClient(url=CLOUD_URL, api_key=CLOUD_KEY, timeout=120)

# ── 1. create the collection on cloud with the same config ───────────────────

info = local.get_collection(COLLECTION)
params = info.config.params
print(f"Local '{COLLECTION}': {info.points_count} points")

if cloud.collection_exists(COLLECTION) and "--recreate" in sys.argv:
    print("Deleting existing cloud collection (--recreate)...")
    cloud.delete_collection(COLLECTION)

if not cloud.collection_exists(COLLECTION):
    print("Creating collection on Qdrant Cloud...")
    cloud.create_collection(
        collection_name=COLLECTION,
        vectors_config=params.vectors,
        sparse_vectors_config=params.sparse_vectors,
        on_disk_payload=params.on_disk_payload,
    )

# ── 2. payload indexes (used for year / source_file filtering) ───────────────

for field, schema in (info.payload_schema or {}).items():
    print(f"Creating payload index: {field} ({schema.data_type})")
    cloud.create_payload_index(
        COLLECTION, field_name=field, field_schema=PayloadSchemaType(schema.data_type)
    )

# ── 3. copy points in batches ────────────────────────────────────────────────

copied, offset = 0, None
while True:
    points, offset = local.scroll(
        COLLECTION, limit=BATCH_SIZE, offset=offset,
        with_payload=True, with_vectors=True,
    )
    if not points:
        break
    cloud.upsert(
        COLLECTION,
        points=[PointStruct(id=p.id, vector=p.vector, payload=p.payload) for p in points],
        wait=True,
    )
    copied += len(points)
    print(f"  copied {copied}/{info.points_count}", end="\r")
    if offset is None:
        break

# ── 4. verify ────────────────────────────────────────────────────────────────

cloud_count = cloud.count(COLLECTION, exact=True).count
print(f"\nLocal points: {info.points_count}   Cloud points: {cloud_count}")
print("Migration OK" if cloud_count == info.points_count else "Counts differ, re-run the script")
