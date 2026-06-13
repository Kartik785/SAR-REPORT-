from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.agents.retrieval_agent import retrieve_customer_data


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/retrieve_customer_data.py <customer_id>")

    customer_id = sys.argv[1]
    result = retrieve_customer_data(customer_id)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()