# PHASE 5.3.2 - DIVAR ADAPTER TEST

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"

sys.path.insert(0, str(PHASE5_DIR))
from integrations.divar_adapter import search_ads_sync

# ==================================================
# LIVE SEARCH TEST
# ==================================================

if __name__ == "__main__":

    query = input("Enter Divar search query: ").strip()
    response = search_ads_sync(query=query, max_results=10)

    print("\n" + "=" * 60)
    print("DIVAR ADAPTER RESULT")
    print("=" * 60)
    print(response.to_dict())
