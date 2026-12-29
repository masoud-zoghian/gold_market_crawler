import csv
import json
from pathlib import Path
from datetime import datetime, timezone

# ==================================================
# PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"

RESULTS_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"
REPORTS_DIR = PROJECT_ROOT / "reports"

# ==================================================
# ROUTE DEFINITIONS
# ==================================================

ROUTES = {
    "RAG": {
        "description": "Retrieval from the project knowledge base",
        "purpose": "Answer factual questions using the knowledge base."
    },
    "RATE_API": {
        "description": "Live market rates",
        "purpose": "Retrieve current gold, coin and currency rates."
    },
    "DETERMINISTIC_CALCULATION": {
        "description": "Deterministic numerical calculations",
        "purpose": "Perform mathematical calculations using known inputs."
    },
    "DIVAR_SEARCH": {
        "description": "Divar advertisement search",
        "purpose": "Search explicitly requested Divar advertisements."
    },
    "CLARIFICATION": {
        "description": "Request clarification",
        "purpose": "Ask the user for essential missing information."
    },
    "OUT_OF_SCOPE": {
        "description": "Unsupported requests",
        "purpose": "Identify requests outside the system scope."
    },
    "MULTI_ROUTE": {
        "description": "Multiple supported routes",
        "purpose": "Identify requests requiring multiple execution routes."
    }
}

# ==================================================
# ROUTER CONFIGURATION
# ==================================================

ROUTERS = {
    "jev": {
        "name": "Jev Router",
        "type": "LLM",
        "model_fallback": "typesafe/jev-1.14",
        "provider_fallback": "GapGPT",
        "evaluation": "Online API benchmark"
    },
    "llm": {
        "name": "GPT-6-Luna Router",
        "type": "LLM",
        "model_fallback": "gpt-6-luna",
        "provider_fallback": "GapGPT",
        "evaluation": "Online API benchmark"
    },
    "rule_based": {
        "name": "Rule-based Router",
        "type": "Rule-based",
        "model_fallback": "Local Python rules",
        "provider_fallback": "Local",
        "evaluation": "Local rule-based benchmark"
    },
    "hybrid": {
        "name": "Hybrid Router",
        "type": "Hybrid",
        "model_fallback": "Jev + GPT-6-Luna + Rule-based",
        "provider_fallback": "GapGPT + Local",
        "evaluation": "Offline recombination"
    }
}

# ==================================================
# LOAD FUNCTIONS
# ==================================================

def load_json(path):

    if not path.exists():
        raise FileNotFoundError(f"Required input file not found: {path}")

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_router_data(router):

    results_path = RESULTS_DIR / f"{router}_results_v1.json"
    metrics_path = RESULTS_DIR / f"{router}_metrics_v1.json"

    results_file = load_json(results_path)
    metrics = load_json(metrics_path)

    results = results_file.get("results", [])
    metadata = results_file.get("metadata", {})

    return {
        "results": results,
        "metadata": metadata,
        "metrics": metrics,
        "results_path": results_path,
        "metrics_path": metrics_path
    }

# ==================================================
# VALIDATE INPUTS
# ==================================================

def validate_inputs(dataset, router_data):

    dataset_ids = {item["id"] for item in dataset}
    if len(dataset_ids) != len(dataset):
        raise ValueError("Duplicate IDs found in dataset.")

    for router, data in router_data.items():
        results = data["results"]
        result_ids = {item["id"] for item in results}

        if len(results) != len(dataset):
            raise ValueError(f"{router}: Dataset and result counts do not match.")

        if dataset_ids != result_ids:
            raise ValueError(f"{router}: Dataset and result IDs do not match.")

        if not data["metrics"].get("classification"):
            raise ValueError(f"{router}: Classification metrics are missing.")

    print("Input validation passed.")

# ==================================================
# CSV WRITER
# ==================================================

def write_csv(path, fieldnames, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

# ==================================================
# 1. PHASE 1 METRICS CSV
# ==================================================

def export_metrics_csv(router_data):
    rows = []
    for router, data in router_data.items():
        metrics = data["metrics"]
        classification = metrics["classification"]
        ambiguity = metrics.get("ambiguity", {})
        latency = metrics.get("latency", {})
        tokens = metrics.get("token_usage", {})
        calibration = metrics.get("confidence_calibration", {})
        errors = metrics.get("error_analysis", {})

        overall_metrics = {
            "total_records": classification.get("total_records"),
            "correct_predictions": classification.get("correct_predictions"),
            "incorrect_predictions": classification.get("incorrect_predictions"),
            "accuracy": classification.get("accuracy"),
            "error_rate": classification.get("error_rate"),
            "macro_precision": classification.get("macro_precision"),
            "macro_recall": classification.get("macro_recall"),
            "macro_f1": classification.get("macro_f1"),

            "ambiguity_precision": ambiguity.get("precision"),
            "ambiguity_recall": ambiguity.get("recall"),
            "ambiguity_f1": ambiguity.get("f1"),

            "average_latency_seconds": latency.get("average_seconds"),
            "median_latency_seconds": latency.get("median_seconds"),
            "p95_latency_seconds": latency.get("p95_seconds"),

            "input_tokens": tokens.get("total_input_tokens"),
            "output_tokens": tokens.get("total_output_tokens"),
            "total_tokens": tokens.get("total_tokens"),

            "ece": calibration.get("ece"),
            "total_errors": errors.get("total_error_records")
        }

        for metric_name, value in overall_metrics.items():
            rows.append({
                "router": router,
                "metric_group": "overall",
                "route": "",
                "metric": metric_name,
                "value": value
            })

        # ------------------------------------------
        # Per-route metrics
        # ------------------------------------------

        for route, values in classification.get("per_route", {}).items():
            for metric_name in ("precision", "recall", "f1", "support"):
                rows.append({
                    "router": router,
                    "metric_group": "per_route",
                    "route": route,
                    "metric": metric_name,
                    "value": values.get(metric_name)
                })

        # ------------------------------------------
        # Error categories
        # ------------------------------------------

        for error_type, count in errors.get("error_distribution", {}).items():
            rows.append({
                "router": router,
                "metric_group": "error_analysis",
                "route": "",
                "metric": error_type,
                "value": count
            })

    output_path = REPORTS_DIR / "phase-1-metrics.csv"
    write_csv(
        output_path,
        [
            "router",
            "metric_group",
            "route",
            "metric",
            "value"
        ],
        rows
    )

    return output_path

# ==================================================
# 2. PHASE 1 ROUTES CSV
# ==================================================

def export_routes_csv(dataset, router_data):

    support = {}
    for item in dataset:
        route = item["expected_route"]
        support[route] = support.get(route, 0) + 1

    rows = []
    for route, definition in ROUTES.items():
        row = {
            "route": route,
            "description": definition["description"],
            "purpose": definition["purpose"],
            "dataset_support": support.get(route, 0)
        }

        for router, data in router_data.items():
            route_metrics = (
                data["metrics"]["classification"]
                .get("per_route", {})
                .get(route, {})
            )

            row[f"{router}_precision"] = route_metrics.get("precision")
            row[f"{router}_recall"] = route_metrics.get("recall")
            row[f"{router}_f1"] = route_metrics.get("f1")

        rows.append(row)

    fields = [
        "route",
        "description",
        "purpose",
        "dataset_support"
    ]

    for router in ROUTERS:
        fields.extend([
            f"{router}_precision",
            f"{router}_recall",
            f"{router}_f1"
        ])

    output_path = REPORTS_DIR / "phase-1-routes.csv"
    write_csv(output_path, fields, rows)
    return output_path

# ==================================================
# 3. MODEL BENCHMARK EVIDENCE CSV
# ==================================================

def export_evidence_csv(router_data):

    rows = []
    for router, config in ROUTERS.items():
        data = router_data[router]
        metadata = data["metadata"]
        classification = data["metrics"]["classification"]
        latency = data["metrics"].get("latency", {})
        model = metadata.get("model", config["model_fallback"])
        provider = metadata.get("provider",  config["provider_fallback"])

        if router == "hybrid":
            model = "typesafe/jev-1.14 + gpt-6-luna"
            provider = "GapGPT + Local Rule-based"

        latency_basis = (metadata.get("latency_basis", "Measured from benchmark run"))
        if router == "hybrid":
            latency_basis = "Estimated parallel latency; not directly measured"

        rows.append({
            "router": router,
            "router_name": config["name"],
            "type": config["type"],
            "model_or_method": model,
            "provider": provider,
            "evaluation_method": config["evaluation"],
            "dataset": metadata.get(
                "dataset",
                DATASET_PATH.name
            ),
            "total_records": classification.get("total_records"),
            "accuracy": classification.get("accuracy"),
            "macro_f1": classification.get("macro_f1"),
            "average_latency_seconds": latency.get("average_seconds"),
            "latency_basis": latency_basis,
            "raw_results_file": data["results_path"].name,
            "metrics_file": data["metrics_path"].name
        })

    output_path = REPORTS_DIR / "model-benchmark-evidence.csv"
    write_csv(
        output_path,
        [
            "router",
            "router_name",
            "type",
            "model_or_method",
            "provider",
            "evaluation_method",
            "dataset",
            "total_records",
            "accuracy",
            "macro_f1",
            "average_latency_seconds",
            "latency_basis",
            "raw_results_file",
            "metrics_file"
        ],
        rows
    )
    return output_path

# ==================================================
# 4. PHASE 1 MARKDOWN REPORT
# ==================================================

def export_markdown_report(dataset, router_data):

    lines = []
    lines.extend([
        "# Phase 1 - Router Design and Evaluation",
        "",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        "",
        "## 1. Objective",
        "",
        "Design and evaluate a routing layer for classifying "
        "Persian user requests before ingestion and execution.",
        "",
        "## 2. Dataset",
        "",
        f"- Total records: {len(dataset)}",
        "- Dataset: `routing_dataset_v1.json`",
        "- Evaluation uses the same dataset for all four methods.",
        "",
        "## 3. Evaluated Methods",
        "",
        "| Router | Method | Accuracy | Macro-F1 |",
        "|---|---|---:|---:|"
    ])

    for router, config in ROUTERS.items():
        classification = (router_data[router]["metrics"]["classification"])
        lines.append(
            f"| {config['name']} "
            f"| {config['type']} "
            f"| {classification.get('accuracy')} "
            f"| {classification.get('macro_f1')} |"
        )

    lines.extend([
        "",
        "## 4. Selected Router",
        "",
        "**Hybrid Router** is selected as the current preferred "
        "approach based on the benchmark results.",
        "",
        "It combines Jev, GPT-6-Luna and Rule-based signals "
        "using a three-signal decision policy with guardrails.",
        "",
        "## 5. Hybrid Performance",
        ""
    ])

    hybrid = router_data["hybrid"]["metrics"]
    classification = hybrid["classification"]
    ambiguity = hybrid.get("ambiguity", {})
    latency = hybrid.get("latency", {})
    tokens = hybrid.get("token_usage", {})
    calibration = hybrid.get("confidence_calibration", {})
    errors = hybrid.get("error_analysis", {})

    lines.extend([
        "| Metric | Value |",
        "|---|---:|",
        f"| Accuracy | {classification.get('accuracy')} |",
        f"| Macro Precision | {classification.get('macro_precision')} |",
        f"| Macro Recall | {classification.get('macro_recall')} |",
        f"| Macro-F1 | {classification.get('macro_f1')} |",
        f"| Correct predictions | {classification.get('correct_predictions')} |",
        f"| Incorrect predictions | {classification.get('incorrect_predictions')} |",
        f"| Ambiguity Precision | {ambiguity.get('precision')} |",
        f"| Ambiguity Recall | {ambiguity.get('recall')} |",
        f"| Ambiguity F1 | {ambiguity.get('f1')} |",
        f"| Average Latency (seconds) | {latency.get('average_seconds')} |",
        f"| Median Latency (seconds) | {latency.get('median_seconds')} |",
        f"| P95 Latency (seconds) | {latency.get('p95_seconds')} |",
        f"| Total Tokens | {tokens.get('total_tokens')} |",
        f"| ECE | {calibration.get('ece')} |",
        f"| Total Errors | {errors.get('total_error_records')} |",
        "",
        "## 6. Error Distribution",
        "",
        "| Error Type | Count |",
        "|---|---:|"
    ])

    for error_type, count in errors.get("error_distribution", {}).items():
        lines.append(f"| {error_type} | {count} |")

    lines.extend([
        "",
        "## 7. Evaluation Limitations",
        "",
        "- The dataset contains 100 Persian routing examples.",
        "- Hybrid uses offline recombination of previously collected "
        "Jev and GPT-6-Luna results with Rule-based signals.",
        "- Hybrid latency is estimated from previous runs and is not "
        "a direct measurement of actual parallel execution.",
        "- Hybrid token usage is the combined usage of both LLMs.",
        "- Confidence values from different models are not necessarily "
        "statistically equivalent; ECE is indicative.",
        "- Hybrid decision rules were developed with reference to "
        "patterns in this dataset. Independent evaluation is needed "
        "to establish generalization.",
        "",
        "## 8. Scope Boundary",
        "",
        "This phase covers router design, benchmarking, comparison, "
        "error analysis and documentation.",
        "",
        "Connecting the selected Router to the Python Orchestrator "
        "is not included in this phase and is deferred to the "
        "appropriate integration phase.",
        "",
        "## 9. Final Decision",
        "",
        "**Phase 1 evaluation is complete.**",
        "",
        "Hybrid is selected as the current preferred Router based "
        "on the available benchmark evidence.",
        "",
        "No claim is made that the router has already been integrated "
        "into the runtime execution pipeline.",
        ""
    ])

    output_path = REPORTS_DIR / "phase-1.md"
    with open(output_path, "w", encoding="utf-8") as file:
        file.write("\n".join(lines))

    return output_path

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 60)
    print("PHASE 1 REPORT EXPORT")
    print("=" * 60)

    # ----------------------------------------------
    # Load dataset and benchmark outputs
    # ----------------------------------------------

    dataset = load_json(DATASET_PATH)
    router_data = {
        router: load_router_data(router)
        for router in ROUTERS
    }

    # ----------------------------------------------
    # Validate all source files
    # ----------------------------------------------

    validate_inputs(dataset, router_data)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------
    # Generate four report files
    # ----------------------------------------------

    outputs = [
        export_markdown_report(dataset, router_data),
        export_metrics_csv(router_data),
        export_routes_csv(dataset, router_data),
        export_evidence_csv(router_data)
    ]

    # ----------------------------------------------
    # Final output
    # ----------------------------------------------

    print("\nGENERATED FILES")
    print("-" * 60)
    for path in outputs:
        print(path)

    print("\nTotal generated files:", len(outputs))
    print("Phase 1 report export completed.")

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
