"""Verification eval runner. Measures verdict accuracy against gold dataset."""
import json
from pathlib import Path
from evals.metrics import compute_verification_metrics, VerificationMetrics

DATASET_PATH = Path(__file__).parent.parent / "datasets" / "verification_gold.jsonl"


def load_verification_dataset() -> list[dict]:
    with open(DATASET_PATH) as f:
        return [json.loads(line) for line in f if line.strip()]


async def run_verification_eval(
    verify_fn,  # async callable: (claim_text) -> VerdictLabel
    dataset: list[dict] | None = None,
) -> VerificationMetrics:
    """Run verification against gold dataset. verify_fn receives claim text, returns verdict string."""
    rows = dataset or load_verification_dataset()
    y_true = []
    y_pred = []
    for row in rows:
        predicted = await verify_fn(row["claim"])
        y_true.append(row["expected_verdict"])
        y_pred.append(predicted)
    return compute_verification_metrics(y_true, y_pred)
