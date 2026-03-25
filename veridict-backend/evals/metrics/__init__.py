from dataclasses import dataclass


@dataclass
class ExtractionMetrics:
    precision: float
    recall: float
    f1: float
    total_gold: int
    total_predicted: int
    matched: int


@dataclass
class VerificationMetrics:
    accuracy: float
    total: int
    correct: int
    per_class: dict[str, dict[str, float]]  # label -> {precision, recall, f1}
    weighted_error_rate: float
    confusion: dict[str, dict[str, int]]   # true_label -> pred_label -> count


FP_WEIGHT = 2.0
FN_WEIGHT = 1.0


def compute_extraction_metrics(
    gold_claims: list[str],
    predicted_claims: list[str],
    iou_threshold: float = 0.5,
) -> ExtractionMetrics:
    """Compute precision/recall/F1 for extracted claims.
    Match: token overlap IoU >= iou_threshold.
    """
    def token_iou(a: str, b: str) -> float:
        ta = set(a.lower().split())
        tb = set(b.lower().split())
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / len(ta | tb)

    matched_gold = set()
    matched_pred = set()
    for i, pred in enumerate(predicted_claims):
        for j, gold in enumerate(gold_claims):
            if j not in matched_gold and token_iou(pred, gold) >= iou_threshold:
                matched_gold.add(j)
                matched_pred.add(i)
                break

    matched = len(matched_gold)
    precision = matched / len(predicted_claims) if predicted_claims else 0.0
    recall = matched / len(gold_claims) if gold_claims else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return ExtractionMetrics(
        precision=precision,
        recall=recall,
        f1=f1,
        total_gold=len(gold_claims),
        total_predicted=len(predicted_claims),
        matched=matched,
    )


def compute_verification_metrics(
    y_true: list[str],
    y_pred: list[str],
) -> VerificationMetrics:
    """Compute accuracy, per-class metrics, and weighted error rate."""
    if not y_true:
        return VerificationMetrics(0.0, 0, 0, {}, 0.0, {})

    correct = sum(t == p for t, p in zip(y_true, y_pred))
    accuracy = correct / len(y_true)

    labels = sorted(set(y_true) | set(y_pred))
    per_class: dict[str, dict[str, float]] = {}
    confusion: dict[str, dict[str, int]] = {}

    for label in labels:
        confusion[label] = {l: 0 for l in labels}

    for t, p in zip(y_true, y_pred):
        confusion[t][p] += 1

    for label in labels:
        tp = confusion[label][label]
        fp = sum(confusion[other][label] for other in labels if other != label)
        fn = sum(confusion[label][other] for other in labels if other != label)
        p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        per_class[label] = {"precision": p, "recall": r, "f1": f1}

    # Weighted error: penalise supported->likely_false (FP) more than reverse (FN)
    fp_count = sum(1 for t, p in zip(y_true, y_pred) if t == "supported" and p == "likely_false")
    fn_count = sum(1 for t, p in zip(y_true, y_pred) if t == "likely_false" and p == "supported")
    wer = (FP_WEIGHT * fp_count + FN_WEIGHT * fn_count) / len(y_true)

    return VerificationMetrics(
        accuracy=accuracy,
        total=len(y_true),
        correct=correct,
        per_class=per_class,
        weighted_error_rate=wer,
        confusion=confusion,
    )


def mrr(ranked_lists: list[list[bool]]) -> float:
    """Mean Reciprocal Rank. Each list is [is_relevant, ...] in rank order."""
    if not ranked_lists:
        return 0.0
    rr_sum = 0.0
    for ranks in ranked_lists:
        for i, relevant in enumerate(ranks, 1):
            if relevant:
                rr_sum += 1.0 / i
                break
    return rr_sum / len(ranked_lists)


def ndcg_at_k(ranked_lists: list[list[bool]], k: int = 5) -> float:
    """NDCG@k. Each list is [is_relevant, ...] in rank order."""
    import math
    if not ranked_lists:
        return 0.0

    def dcg(ranks: list[bool], k: int) -> float:
        return sum(int(r) / math.log2(i + 2) for i, r in enumerate(ranks[:k]))

    scores = []
    for ranks in ranked_lists:
        ideal = sorted(ranks, reverse=True)
        d = dcg(ranks, k)
        id_ = dcg(ideal, k)
        scores.append(d / id_ if id_ > 0 else 0.0)
    return sum(scores) / len(scores)
