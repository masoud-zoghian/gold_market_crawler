import json
from pathlib import Path
from collections import Counter

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
DATASET_PATH = BASE_DIR / "data" / "benchmark" / "routing_dataset_v1.json"

# ==================================================
# ALLOWED ROUTES
# ==================================================

ALLOWED_ROUTES = {
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
    "CLARIFICATION",
    "OUT_OF_SCOPE",
    "MULTI_ROUTE",
}

EXECUTABLE_ROUTES = {
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
}

# ==================================================
# LOAD DATASET
# ==================================================

def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# VALIDATION
# ==================================================

def validate_dataset(data):
    errors = []
    warnings = []

    if not isinstance(data, list):
        return ["Dataset root must be a JSON array."], warnings

    if len(data) != 100:
        errors.append(f"Expected 100 records, found {len(data)}.")

    ids = [item.get("id") for item in data if isinstance(item, dict)]

    if len(ids) != len(set(ids)):
        errors.append("Duplicate IDs detected.")

    expected_ids = {f"R{i:03d}" for i in range(1, 101)}
    actual_ids = set(ids)

    if actual_ids != expected_ids:
        errors.append("IDs must cover R001 through R100 exactly.")

    route_counts = Counter()
    required_fields = {
        "id",
        "query",
        "expected_route",
        "intent",
        "expected_subroutes",
        "requires_clarification",
        "difficulty",
    }

    for index, item in enumerate(data, start=1):

        if not isinstance(item, dict):
            errors.append(f"Record {index} is not an object.")
            continue

        record_id = item.get("id", f"INDEX_{index}")

        # ------------------------------------------
        # Required fields
        # ------------------------------------------

        missing = required_fields - item.keys()
        if missing:
            errors.append(f"{record_id}: Missing fields: {sorted(missing)}")
            continue

        # ------------------------------------------
        # Basic field validation
        # ------------------------------------------

        for field in ("query", "intent"):
            if not isinstance(item[field], str) or not item[field].strip():
                errors.append(f"{record_id}: Invalid {field}.")

        route = item["expected_route"]
        if route not in ALLOWED_ROUTES:
            errors.append(f"{record_id}: Invalid route: {route}")
            continue

        route_counts[route] += 1
        if not isinstance(item["requires_clarification"], bool):
            errors.append(f"{record_id}: requires_clarification must be Boolean.")

        if item["difficulty"] not in {"easy", "medium", "hard"}:
            errors.append(f"{record_id}: Invalid difficulty.")

        # ------------------------------------------
        # Subroutes
        # ------------------------------------------

        subroutes = item["expected_subroutes"]
        if not isinstance(subroutes, list):
            errors.append(f"{record_id}: expected_subroutes must be a list.")
            continue

        if len(subroutes) != len(set(subroutes)):
            errors.append(f"{record_id}: Duplicate subroutes.")

        for subroute in subroutes:
            if subroute not in EXECUTABLE_ROUTES:
                errors.append(f"{record_id}: Invalid executable subroute: {subroute}")

        if route == "MULTI_ROUTE":
            unsupported = item.get("expected_unsupported_parts", [])

            if not subroutes:
                errors.append(f"{record_id}: MULTI_ROUTE needs at least one executable subroute.")

            if len(subroutes) < 2 and not unsupported:
                errors.append(
                    f"{record_id}: MULTI_ROUTE needs multiple routes unless it also contains unsupported parts."
                )

        elif subroutes:
            errors.append(f"{record_id}: Non-MULTI_ROUTE record has subroutes.")

        # ------------------------------------------
        # Clarification consistency
        # ------------------------------------------

        if route == "CLARIFICATION":
            if item["requires_clarification"] is not True:
                errors.append(f"{record_id}: CLARIFICATION must require clarification.")

        # ------------------------------------------
        # Unsupported parts
        # ------------------------------------------

        unsupported = item.get("expected_unsupported_parts", [])
        if not isinstance(unsupported, list):
            errors.append(f"{record_id}: expected_unsupported_parts must be a list.")

        # ------------------------------------------
        # Post-retrieval evaluation
        # ------------------------------------------

        post = item.get("expected_post_retrieval")
        if post is not None:

            if route not in {"RAG", "MULTI_ROUTE"}:
                errors.append(f"{record_id}: Post-retrieval evaluation requires RAG or MULTI_ROUTE.")
            
            elif not isinstance(post, dict):
                errors.append(f"{record_id}: expected_post_retrieval must be an object.")

            elif post.get("evidence_status") not in {"sufficient", "insufficient", "conflicting",}:
                errors.append(f"{record_id}: Invalid evidence_status.")

            elif post.get("expected_outcome") not in {"ANSWER", "INSUFFICIENT_EVIDENCE", "CONFLICTING_EVIDENCE",}:
                errors.append(f"{record_id}: Invalid expected_outcome.")

    return errors, warnings, route_counts

# ==================================================
# REPORT
# ==================================================

def main():
    print("=" * 55)
    print("ROUTING DATASET VALIDATION")
    print("=" * 55)

    try:
        data = load_dataset()
    except Exception as exc:
        print(f"Dataset loading failed: {exc}")
        return

    errors, warnings, route_counts = validate_dataset(data)
    print(f"\nTotal records: {len(data)}")
    print("\nROUTE DISTRIBUTION")
    print("-" * 40)

    for route in sorted(ALLOWED_ROUTES):
        print(f"{route:<32} {route_counts.get(route, 0)}")

    evidence_count = sum(
        1 for item in data
        if isinstance(item, dict) and "expected_post_retrieval" in item
    )

    print(f"\nEvidence evaluation records: {evidence_count}")
    print("\nVALIDATION ERRORS")
    print("-" * 40)

    if errors:
        for error in errors:
            print(f"[ERROR] {error}")
    else:
        print("No structural errors found.")

    print("\nVALIDATION RESULT")
    print("-" * 40)

    if errors:
        print("FAILED")
    else:
        print("PASSED")

    print("=" * 55)


if __name__ == "__main__":
    main()
