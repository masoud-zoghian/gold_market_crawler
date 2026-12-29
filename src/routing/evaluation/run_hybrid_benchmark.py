import json
import sys
from pathlib import Path
from datetime import datetime, timezone

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"

JEV_RESULTS_PATH = PROJECT_ROOT / "data" / "benchmark" / "results" / "jev_results_v1.json"
LLM_RESULTS_PATH =  PROJECT_ROOT / "data" / "benchmark" / "results" / "llm_results_v1.json"

OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"
OUTPUT_PATH = OUTPUT_DIR / "hybrid_results_v1.json"

ROUTES = {
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
    "CLARIFICATION",
    "OUT_OF_SCOPE",
    "MULTI_ROUTE",
}

# ==================================================
# IMPORT EXISTING RULE-BASED ROUTER
# ==================================================

sys.path.insert(0, str(PROJECT_ROOT / "src" / "routing"))
from rule_based_router import route_query

# ==================================================
# LOAD EXISTING RESULTS
# ==================================================

def load_json(path):

    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def extract_results(data):

    if isinstance(data, dict):
        return data.get("results", [])

    if isinstance(data, list):
        return data

    raise ValueError("Invalid benchmark result format.")

# ==================================================
# TEXT HELPERS
# ==================================================

def normalize_text(text):
    return (
        text.replace("ي", "ی")
        .replace("ك", "ک")
        .replace("\u200c", " ")
        .strip()
    )


def has_specific_asset(query):
    text = normalize_text(query)
    specific_terms = (
        "۱۸",
        "18",
        "۲۴",
        "24",
        "مثقال",
        "آب شده",
        "آب‌شده",
        "امامی",
        "نیم سکه",
        "ربع سکه",
        "سکه گرمی",
    )
    return any(term in text for term in specific_terms)


def is_factual_retrieval_query(query):
    text = normalize_text(query)
    factual_terms = (
        "آمار",
        "میزان تولید",
        "تولید",
    )
    return any(term in text for term in factual_terms)

# ==================================================
# TOKEN NORMALIZATION
# ==================================================

def normalize_usage(usage):
    usage = usage or {}
    return {
        "input_tokens": usage.get(
            "input_tokens",
            usage.get("prompt_tokens", 0)
        ) or 0,

        "output_tokens": usage.get(
            "output_tokens",
            usage.get("completion_tokens", 0)
        ) or 0
    }

# ==================================================
# HYBRID DECISION LAYER
# ==================================================

def decide_hybrid(query, jev, llm, rule):

    jev_ok = (
        jev.get("status") == "success"
        and jev.get("predicted_route") in ROUTES
    )

    llm_ok = (
        llm.get("status") == "success"
        and llm.get("predicted_route") in ROUTES
    )

    jev_route = jev.get("predicted_route")
    llm_route = llm.get("predicted_route")
    rule_route = rule["route"]

    rule_confidence = rule["confidence"]
    jev_confidence = jev.get("confidence") or 0
    llm_confidence = llm.get("confidence") or 0

    # ----------------------------------------------
    # Both language models failed
    # ----------------------------------------------

    if not jev_ok and not llm_ok:
        return (
            rule_route,
            rule_confidence,
            "rule_only_fallback",
            "rule_based"
        )

    # ----------------------------------------------
    # Only one language model succeeded
    # ----------------------------------------------

    if jev_ok and not llm_ok:
        if jev_route == rule_route:
            return (
                jev_route,
                min(jev_confidence, rule_confidence),
                "jev_rule_agreement",
                "jev_and_rule"
            )

        return (
            "CLARIFICATION",
            0.0,
            "single_model_rule_disagreement",
            "unresolved"
        )

    if llm_ok and not jev_ok:
        if llm_route == rule_route:
            return (
                llm_route,
                min(llm_confidence, rule_confidence),
                "llm_rule_agreement",
                "llm_and_rule"
            )

        return (
            "CLARIFICATION",
            0.0,
            "single_model_rule_disagreement",
            "unresolved"
        )

    # ----------------------------------------------
    # Both models agree
    # ----------------------------------------------

    if jev_route == llm_route:

        # Guard 1:
        # Generic gold / coin price without enough
        # product or purity specification.

        if (
            jev_route == "RATE_API"
            and rule_route == "CLARIFICATION"
            and not has_specific_asset(query)
        ):

            return (
                "CLARIFICATION",
                rule_confidence,
                "guard_missing_asset_specification",
                "rule_based"
            )

        # Guard 2:
        # Statistical and factual questions should
        # enter RAG before evidence sufficiency
        # is evaluated.

        if (
            jev_route == "CLARIFICATION"
            and rule_route == "RAG"
            and rule_confidence >= 0.85
            and is_factual_retrieval_query(query)
        ):

            return (
                "RAG",
                rule_confidence,
                "guard_factual_retrieval",
                "rule_based"
            )

        # Guard 3:
        # Explicit external market source.

        text = normalize_text(query)

        if (
            jev_route == "RATE_API"
            and rule_route == "OUT_OF_SCOPE"
            and "بورس نیویورک" in text
        ):

            return (
                "OUT_OF_SCOPE",
                rule_confidence,
                "guard_external_market_scope",
                "rule_based"
            )

        # Normal model agreement.

        return (
            jev_route,
            min(jev_confidence, llm_confidence),
            "model_consensus",
            "jev_and_llm"
        )

    # ----------------------------------------------
    # Models disagree: use the third signal
    # ----------------------------------------------

    if jev_route == rule_route:
        return (
            jev_route,
            min(jev_confidence, rule_confidence),
            "jev_rule_agreement",
            "jev_and_rule"
        )

    if llm_route == rule_route:
        return (
            llm_route,
            min(llm_confidence, rule_confidence),
            "llm_rule_agreement",
            "llm_and_rule"
        )

    # All three selected different routes.
    # Use Rule-based as the tie-breaker.

    return (
        rule_route,
        rule_confidence,
        "rule_tiebreak_all_different",
        "rule_based"
    )

# ==================================================
# SAVE RESULTS
# ==================================================

def save_results(results, metadata):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = {
        "metadata": metadata,
        "results": results
    }

    temp_path = OUTPUT_PATH.with_suffix(".tmp")
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)

    temp_path.replace(OUTPUT_PATH)

# ==================================================
# MAIN HYBRID BENCHMARK
# ==================================================

def main():
    print("=" * 60)
    print("HYBRID ROUTER - OFFLINE BENCHMARK")
    print("=" * 60)

    # ----------------------------------------------
    # Load dataset and previous benchmark results
    # ----------------------------------------------

    dataset = load_json(DATASET_PATH)

    jev_data = load_json(JEV_RESULTS_PATH)
    llm_data = load_json(LLM_RESULTS_PATH)

    jev_results = extract_results(jev_data)
    llm_results = extract_results(llm_data)

    if len(dataset) != 100:
        raise ValueError("Expected 100 dataset records.")

    jev_map = {item["id"]: item for item in jev_results}
    llm_map = {item["id"]: item for item in llm_results}

    if len(jev_map) != 100 or len(llm_map) != 100:
        raise ValueError("Expected 100 unique results from each model.")

    print("\nDataset records:", len(dataset))
    print("Jev records:", len(jev_map))
    print("GPT-6-Luna records:", len(llm_map))

    # ----------------------------------------------
    # Metadata
    # ----------------------------------------------

    metadata = {
        "router": "HYBRID",
        "version": "v1",
        "evaluation_type": "offline_recombination",
        "models": [
            "typesafe/jev-1.14",
            "gpt-6-luna"
        ],
        "third_signal": "rule_based",
        "dataset": DATASET_PATH.name,
        "total_records": len(dataset),
        "decision_policy": "three_signal_with_guardrails",
        "latency_basis": (
            "estimated_parallel_latency_from_previous_runs"
        ),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None
    }
    results = []

    # ----------------------------------------------
    # Process records
    # ----------------------------------------------

    for index, item in enumerate(dataset, start=1):

        record_id = item["id"]
        query = item["query"]

        if record_id not in jev_map or record_id not in llm_map:
            raise ValueError(f"Missing model result for {record_id}")

        jev = jev_map[record_id]
        llm = llm_map[record_id]

        if (
            jev.get("expected_route") != item["expected_route"]
            or llm.get("expected_route") != item["expected_route"]
        ):
            raise ValueError(f"Expected route mismatch for {record_id}")

        # ------------------------------------------
        # Run existing Rule-based Router
        # ------------------------------------------

        rule = route_query(query)

        # ------------------------------------------
        # Hybrid decision
        # ------------------------------------------

        route, confidence, decision, source = decide_hybrid(query, jev, llm, rule)

        # ------------------------------------------
        # Aggregate token usage
        # ------------------------------------------

        jev_usage = normalize_usage(jev.get("usage"))
        llm_usage = normalize_usage(llm.get("usage"))

        total_input_tokens = (
            jev_usage["input_tokens"]
            + llm_usage["input_tokens"]
        )

        total_output_tokens = (
            jev_usage["output_tokens"]
            + llm_usage["output_tokens"]
        )

        # ------------------------------------------
        # Estimated parallel latency
        # ------------------------------------------

        jev_latency = jev.get("latency_seconds") or 0
        llm_latency = llm.get("latency_seconds") or 0
        rule_latency = rule.get("latency_seconds") or 0

        estimated_latency = (
            max(jev_latency, llm_latency)
            + rule_latency
        )

        # ------------------------------------------
        # Save record
        # ------------------------------------------

        result = {
            "id": record_id,
            "query": query,
            "expected_route": item["expected_route"],
            "predicted_route": route,
            "confidence": confidence,
            "confidence_source": source,
            "latency_seconds": round(estimated_latency, 4),
            "usage": {
                "input_tokens": total_input_tokens,
                "output_tokens": total_output_tokens
            },
            "jev": {
                "route": jev.get("predicted_route"),
                "confidence": jev.get("confidence"),
                "status": jev.get("status")
            },
            "llm": {
                "route": llm.get("predicted_route"),
                "confidence": llm.get("confidence"),
                "status": llm.get("status")
            },
            "rule_based": {
                "route": rule.get("route"),
                "confidence": rule.get("confidence"),
                "latency_seconds": rule_latency
            },
            "hybrid_decision": decision,
            "status": "success"
        }

        results.append(result)

        print(
            f"[{index}/100] {record_id} | "
            f"Jev={jev.get('predicted_route')} | "
            f"GPT={llm.get('predicted_route')} | "
            f"Rule={rule.get('route')} | "
            f"Hybrid={route}"
        )

    # ----------------------------------------------
    # Final metrics
    # ----------------------------------------------

    correct = sum(
        item["predicted_route"] == item["expected_route"]
        for item in results
    )

    incorrect = len(results) - correct
    metadata["completed_at"] = datetime.now(timezone.utc).isoformat()

    metadata["correct_predictions"] = correct
    metadata["incorrect_predictions"] = incorrect
    metadata["accuracy"] = round(correct / len(results), 4)

    save_results(results, metadata)

    print("\n" + "=" * 60)
    print("HYBRID BENCHMARK FINISHED")
    print("=" * 60)
    print("Total records:", len(results))
    print("Correct predictions:", correct)
    print("Incorrect predictions:", incorrect)
    print("Accuracy:", f"{correct / len(results):.2%}")

    print("\nDecision distribution:")

    from collections import Counter

    counts = Counter(
        item["hybrid_decision"]
        for item in results
    )

    for decision, count in counts.items():
        print(f"{decision}: {count}")

    print("\nOutput saved to:")
    print(OUTPUT_PATH)

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
