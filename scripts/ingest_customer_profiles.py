from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.agents.ingestion_agent import ingest_customer_profiles


def main() -> None:
    result = ingest_customer_profiles(reset_index=True)
    print("Customer profile ingestion completed.")
    print(f"PDFs: {result.pdf_count}")
    print(f"Documents: {result.document_count}")
    print(f"Chunks: {result.chunk_count}")
    print(f"Chroma collection: {result.collection_name}")
    print(f"Persist directory: {result.persist_directory}")


if __name__ == "__main__":
    main()