"""End-to-end eval runner."""
import json
from pathlib import Path
from evals.metrics import compute_verification_metrics, VerificationMetrics

DATASET_PATH = Path(__file__).parent.parent / "datasets" / "end_to_end_gold.jsonl"


def load_e2e_dataset() -> list[dict]:
    with open(DATASET_PATH) as f:
        return [json.loads(line) for line in f if line.strip()]


async def run_e2e_eval(
    pipeline_fn,  # async callable: (url, article_text) -> dict[claim_text, verdict]
    dataset: list[dict] | None = None,
) -> VerificationMetrics:
    rows = dataset or load_e2e_dataset()
    y_true = []
    y_pred = []
    for row in rows:
        results = await pipeline_fn(row["url"])
        for claim_entry in row["claims"]:
            predicted = results.get(claim_entry["text"], "questionable")
            y_true.append(claim_entry["expected_verdict"])
            y_pred.append(predicted)
    return compute_verification_metrics(y_true, y_pred)
