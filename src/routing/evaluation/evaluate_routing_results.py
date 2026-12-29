import json
import csv
import math
import statistics
from pathlib import Path
from collections import Counter
import argparse

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"
OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"

ROUTES = [
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
    "CLARIFICATION",
    "OUT_OF_SCOPE",
    "MULTI_ROUTE",
]

ECE_BINS = 10

# ==================================================
# LOAD INPUT FILES
# ==================================================

def load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# BASIC METRICS
# ==================================================

def safe_divide(numerator, denominator):
    if denominator == 0:
        return 0.0
    return numerator / denominator


def calculate_classification_metrics(dataset, results):

    confusion = {
        actual: {predicted: 0 for predicted in ROUTES} for actual in ROUTES
        }

    class_metrics = {}
    for actual in ROUTES:
        tp = confusion[actual][actual]

        # Filled after confusion matrix construction.
        class_metrics[actual] = {
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "support": 0,
        }

    valid_predictions = 0
    correct_predictions = 0
    for item in results:
        actual = item.get("expected_route")
        predicted = item.get("predicted_route")

        if actual not in ROUTES:
            continue

        if predicted not in ROUTES:
            continue

        confusion[actual][predicted] += 1
        valid_predictions += 1

        if actual == predicted:
            correct_predictions += 1

    for route in ROUTES:
        tp = confusion[route][route]
        support = sum(confusion[route].values())
        predicted_total = sum(
            confusion[actual][route]
            for actual in ROUTES
        )

        precision = safe_divide(tp, predicted_total)
        recall = safe_divide(tp, support)

        f1 = safe_divide(2 * precision * recall, precision + recall)

        class_metrics[route] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support,
        }

    macro_precision = statistics.mean(class_metrics[r]["precision"] for r in ROUTES)

    macro_recall = statistics.mean(class_metrics[r]["recall"] for r in ROUTES)

    macro_f1 = statistics.mean(class_metrics[r]["f1"] for r in ROUTES)

    total_records = len(dataset)

    # Invalid or missing predictions count as incorrect.
    accuracy = safe_divide(correct_predictions, total_records)

    return {
        "total_records": total_records,
        "valid_predictions": valid_predictions,
        "invalid_or_missing_predictions": (total_records - valid_predictions),

        "correct_predictions": correct_predictions,
        "incorrect_predictions": (total_records - correct_predictions),
        "accuracy": round(accuracy, 4),
        
        "error_rate": round(1 - accuracy, 4),
        "macro_precision": round(macro_precision, 4),
        "macro_recall": round(macro_recall, 4),
        "macro_f1": round(macro_f1, 4),
        
        "per_route": class_metrics,
        "confusion_matrix": confusion,
    }

# ==================================================
# AMBIGUITY DETECTION
# ==================================================

def calculate_ambiguity_metrics(dataset, results):

    dataset_by_id = {item["id"]: item for item in dataset}
    tp = 0
    fp = 0
    fn = 0
    tn = 0

    for result in results:

        source = dataset_by_id.get(result["id"], {})
        actual_ambiguous = source.get("requires_clarification", False)
        predicted_ambiguous = (result.get("predicted_route") == "CLARIFICATION")

        if actual_ambiguous and predicted_ambiguous:
            tp += 1

        elif not actual_ambiguous and predicted_ambiguous:
            fp += 1

        elif actual_ambiguous and not predicted_ambiguous:
            fn += 1

        else:
            tn += 1

    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)
    f1 = safe_divide(2 * precision * recall, precision + recall)

    return {
        "ambiguous_samples": tp + fn,
        "non_ambiguous_samples": tn + fp,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }

# ==================================================
# ERROR PATTERN CLASSIFICATION
# ==================================================

def classify_error(expected, predicted):

    if predicted not in ROUTES:
        return "INVALID_OR_MISSING_OUTPUT"

    if expected == predicted:
        return None

    if expected == "CLARIFICATION":
        return "CLARIFICATION_FAILURE"

    if expected == "MULTI_ROUTE":
        return "MULTI_ROUTE_FAILURE"

    if expected == "OUT_OF_SCOPE":
        return "SCOPE_ERROR"

    if predicted == "OUT_OF_SCOPE":
        return "FALSE_OUT_OF_SCOPE"

    return "ROUTE_CONFUSION"


def build_error_records(results):

    errors = []
    for item in results:
        expected = item.get("expected_route")
        predicted = item.get("predicted_route")
        error_type = classify_error(expected, predicted)

        if error_type is None:
            continue

        errors.append({
            "id": item.get("id"),
            "query": item.get("query"),
            "expected_route": expected,
            "predicted_route": predicted,
            "confidence": item.get("confidence"),
            "error_type": error_type,
            "http_status": item.get("http_status"),
            "error": item.get("error"),
        })

    return errors

# ==================================================
# LATENCY METRICS
# ==================================================

def percentile(values, percentile_value):
    if not values:
        return None

    ordered = sorted(values)
    index = max(
        0,
        math.ceil(
            percentile_value / 100 * len(ordered)
        ) - 1
    )

    return ordered[index]


def calculate_latency(results):
    values = [
        item["latency_seconds"]
        for item in results
        if item.get("status") == "success"
        and isinstance(item.get("latency_seconds"), (int, float))
    ]

    if not values:
        return {
            "successful_requests_with_latency": 0,
            "average_seconds": None,
            "median_seconds": None,
            "p95_seconds": None,
            "minimum_seconds": None,
            "maximum_seconds": None,
        }

    return {
        "successful_requests_with_latency": len(values),
        "average_seconds": round(statistics.mean(values), 4),
        "median_seconds": round(statistics.median(values), 4),
        "p95_seconds": round(percentile(values, 95), 4),
        "minimum_seconds": round(min(values), 4),
        "maximum_seconds": round(max(values), 4),
    }

# ==================================================
# TOKEN USAGE
# ==================================================

def calculate_token_usage(results):

    input_tokens = 0
    output_tokens = 0
    requests_with_usage = 0

    for item in results:
        usage = item.get("usage") or {}
        current_input = usage.get("input_tokens", 0) or 0
        current_output = usage.get("output_tokens", 0) or 0

        input_tokens += current_input
        output_tokens += current_output

        if usage:
            requests_with_usage += 1

    return {
        "requests_with_usage": requests_with_usage,
        "total_input_tokens": input_tokens,
        "total_output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "average_tokens_per_record": round(
            safe_divide(
                input_tokens + output_tokens,
                len(results)
            ),
            2
        ),
    }

# ==================================================
# CONFIDENCE CALIBRATION (ECE)
# ==================================================

def calculate_ece(results):

    samples = []
    for item in results:

        confidence = item.get("confidence")
        predicted = item.get("predicted_route")
        expected = item.get("expected_route")

        if not isinstance(confidence, (int, float)):
            continue

        if not 0 <= confidence <= 1:
            continue

        if predicted not in ROUTES or expected not in ROUTES:
            continue

        samples.append({
            "confidence": confidence,
            "correct": int(predicted == expected),
        })

    if not samples:
        return {
            "sample_count": 0,
            "bin_count": ECE_BINS,
            "ece": None,
            "bins": [],
        }

    bins = []
    weighted_error = 0.0
    total = len(samples)

    for bin_index in range(ECE_BINS):

        lower = bin_index / ECE_BINS
        upper = (bin_index + 1) / ECE_BINS

        if bin_index == ECE_BINS - 1:
            selected = [
                s for s in samples
                if lower <= s["confidence"] <= upper
            ]
        else:
            selected = [
                s for s in samples
                if lower <= s["confidence"] < upper
            ]

        if not selected:
            continue

        average_confidence = statistics.mean(s["confidence"] for s in selected)
        accuracy = statistics.mean(s["correct"] for s in selected)
        gap = abs(accuracy - average_confidence)
        weighted_error += (len(selected) / total) * gap

        bins.append({
            "range": f"{lower:.1f}-{upper:.1f}",
            "count": len(selected),
            "average_confidence": round(average_confidence, 4),
            "accuracy": round(accuracy, 4),
            "gap": round(gap, 4),
        })

    return {
        "sample_count": total,
        "bin_count": ECE_BINS,
        "ece": round(weighted_error, 4),
        "bins": bins,
    }

# ==================================================
# SAVE OUTPUTS
# ==================================================

def save_error_csv(errors, errors_path):
    fields = [
        "id",
        "query",
        "expected_route",
        "predicted_route",
        "confidence",
        "error_type",
        "http_status",
        "error",
    ]

    with open(errors_path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(errors)

# ==================================================
# MAIN
# ==================================================

def main():
    parser = argparse.ArgumentParser(description="Evaluate routing benchmark results.")
    parser.add_argument(
        "--router",
        required=True,
        choices=["jev", "llm", "rule_based", "hybrid"],
        help="Select router results to evaluate."
    )

    args = parser.parse_args()

    # ----------------------------------------------
    # Input and output paths
    # ----------------------------------------------

    results_path = OUTPUT_DIR / f"{args.router}_results_v1.json"
    metrics_path = OUTPUT_DIR / f"{args.router}_metrics_v1.json"
    errors_path = OUTPUT_DIR / f"{args.router}_errors_v1.csv"

    print("=" * 55)
    print("ROUTING RESULTS EVALUATION")
    print("=" * 55)
    print("Router:", args.router.upper())
    print("Input:", results_path.name)

    # ----------------------------------------------
    # Load input files
    # ----------------------------------------------

    dataset = load_json(DATASET_PATH)
    result_file = load_json(results_path)
    results = result_file["results"]

    if len(dataset) != len(results):
        raise ValueError("Dataset and results record counts do not match.")

    dataset_ids = {item["id"] for item in dataset}
    result_ids = {item["id"] for item in results}

    if dataset_ids != result_ids:
        raise ValueError("Dataset IDs and result IDs do not match.")

    # ----------------------------------------------
    # Calculate metrics
    # ----------------------------------------------

    classification = calculate_classification_metrics(dataset, results)
    ambiguity = calculate_ambiguity_metrics(dataset, results)

    latency = calculate_latency(results)
    tokens = calculate_token_usage(results)

    calibration = calculate_ece(results)
    errors = build_error_records(results)

    error_distribution = dict(Counter(item["error_type"] for item in errors))

    # ----------------------------------------------
    # Build report
    # ----------------------------------------------

    report = {
        "router": args.router,
        "source": results_path.name,
        "classification": classification,
        "ambiguity": ambiguity,
        "error_analysis": {
            "total_error_records": len(errors),
            "error_distribution": error_distribution,
        },
        "latency": latency,
        "token_usage": tokens,
        "confidence_calibration": calibration,
    }

    # ----------------------------------------------
    # Save outputs
    # ----------------------------------------------

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(metrics_path, "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=4)

    save_error_csv(errors, errors_path)

    # ----------------------------------------------
    # Terminal report
    # ----------------------------------------------

    print("\nCLASSIFICATION")
    print("-" * 55)
    print("Total records:", classification["total_records"])
    print("Correct:", classification["correct_predictions"])
    print("Incorrect:", classification["incorrect_predictions"])
    print("Accuracy:", classification["accuracy"])
    print("Error rate:", classification["error_rate"])
    print("Macro-F1:", classification["macro_f1"])
    print("\nPER-ROUTE METRICS")
    print("-" * 55)

    for route, values in classification["per_route"].items():
        print(
            f"{route:32} "
            f"P={values['precision']:.4f} "
            f"R={values['recall']:.4f} "
            f"F1={values['f1']:.4f} "
            f"N={values['support']}"
        )

    print("\nAMBIGUITY")
    print("-" * 55)
    print(json.dumps(ambiguity, ensure_ascii=False, indent=4))

    print("\nERROR DISTRIBUTION")
    print("-" * 55)
    print(json.dumps(error_distribution, ensure_ascii=False, indent=4))

    print("\nLATENCY")
    print("-" * 55)
    print(json.dumps(latency, ensure_ascii=False, indent=4))

    print("\nTOKEN USAGE")
    print("-" * 55)
    print(json.dumps(tokens, ensure_ascii=False, indent=4))

    print("\nCONFIDENCE CALIBRATION")
    print("-" * 55)
    print("ECE:", calibration["ece"])
    print("Samples:", calibration["sample_count"])

    print("\n" + "=" * 55)
    print("EVALUATION COMPLETED")
    print("=" * 55)

    print("\nMetrics:", metrics_path)
    print("Errors:", errors_path)

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
