import pytest
from evals.metrics import (
    compute_extraction_metrics,
    compute_verification_metrics,
    mrr,
    ndcg_at_k,
    FP_WEIGHT,
    FN_WEIGHT,
)


# ======================== Extraction metrics tests ========================

def test_extraction_perfect_match():
    gold = ["A B C"]
    pred = ["A B C"]
    m = compute_extraction_metrics(gold, pred)
    assert m.precision == 1.0
    assert m.recall == 1.0
    assert m.f1 == 1.0
    assert m.matched == 1


def test_extraction_partial_match():
    gold = ["Alpha Beta Gamma", "Delta Epsilon Zeta", "Eta Theta Iota"]
    # Two predictions that closely match the first two gold claims
    pred = ["Alpha Beta Gamma", "Delta Epsilon Zeta"]
    m = compute_extraction_metrics(gold, pred)
    assert m.precision == 1.0
    assert abs(m.recall - 2 / 3) < 1e-9
    assert m.matched == 2


def test_extraction_no_match():
    gold = ["Alpha Beta Gamma"]
    pred = ["Completely Different Words"]
    m = compute_extraction_metrics(gold, pred)
    assert m.precision == 0.0
    assert m.recall == 0.0
    assert m.f1 == 0.0
    assert m.matched == 0


def test_extraction_empty_predictions():
    gold = ["Alpha Beta Gamma"]
    pred = []
    m = compute_extraction_metrics(gold, pred)
    assert m.precision == 0.0
    assert m.recall == 0.0
    assert m.f1 == 0.0
    assert m.matched == 0


# ======================== Verification metrics tests ========================

def test_verification_perfect_accuracy():
    y_true = ["supported", "likely_false", "questionable"]
    y_pred = ["supported", "likely_false", "questionable"]
    m = compute_verification_metrics(y_true, y_pred)
    assert m.accuracy == 1.0
    assert m.correct == 3


def test_verification_all_wrong():
    y_true = ["supported", "supported"]
    y_pred = ["likely_false", "likely_false"]
    m = compute_verification_metrics(y_true, y_pred)
    assert m.accuracy == 0.0
    assert m.correct == 0


def test_verification_fp_weight():
    # 1 FP: supported -> likely_false, total N=2
    y_true = ["supported", "supported"]
    y_pred = ["likely_false", "supported"]
    m = compute_verification_metrics(y_true, y_pred)
    expected_wer = FP_WEIGHT * 1 / 2
    assert abs(m.weighted_error_rate - expected_wer) < 1e-9


def test_verification_fn_weight():
    # 1 FN: likely_false -> supported, total N=2
    y_true = ["likely_false", "likely_false"]
    y_pred = ["supported", "likely_false"]
    m = compute_verification_metrics(y_true, y_pred)
    expected_wer = FN_WEIGHT * 1 / 2
    assert abs(m.weighted_error_rate - expected_wer) < 1e-9


def test_verification_per_class_precision_recall():
    # Controlled confusion matrix:
    # True: supported x3, likely_false x2
    # Pred: supported x2 correct, 1 supported misclassified as likely_false
    #       likely_false x2 correct
    y_true = ["supported", "supported", "supported", "likely_false", "likely_false"]
    y_pred = ["supported", "supported", "likely_false", "likely_false", "likely_false"]
    m = compute_verification_metrics(y_true, y_pred)

    # supported: tp=2, fp=0 (no likely_false predicted as supported), fn=1
    # precision = 2/(2+0) = 1.0
    # recall = 2/(2+1) = 0.667
    assert abs(m.per_class["supported"]["precision"] - 1.0) < 1e-9
    assert abs(m.per_class["supported"]["recall"] - 2 / 3) < 1e-9

    # likely_false: tp=2, fp=1 (1 supported misclassified as likely_false), fn=0
    # precision = 2/(2+1) = 0.667
    # recall = 2/(2+0) = 1.0
    assert abs(m.per_class["likely_false"]["precision"] - 2 / 3) < 1e-9
    assert abs(m.per_class["likely_false"]["recall"] - 1.0) < 1e-9


# ======================== MRR tests ========================

def test_mrr_first_hit_at_rank_1():
    ranked_lists = [[True, False, False]]
    assert mrr(ranked_lists) == 1.0


def test_mrr_first_hit_at_rank_2():
    ranked_lists = [[False, True, False]]
    assert mrr(ranked_lists) == 0.5


def test_mrr_no_hit():
    ranked_lists = [[False, False]]
    assert mrr(ranked_lists) == 0.0


# ======================== NDCG tests ========================

def test_ndcg_perfect():
    # All relevant — DCG equals ideal DCG
    ranked_lists = [[True, True, True]]
    result = ndcg_at_k(ranked_lists, k=3)
    assert abs(result - 1.0) < 1e-9


def test_ndcg_at_k_clips_to_k():
    # 10 items, only item at position 4 is relevant — outside k=3 window
    # So NDCG@3 should be 0
    ranked = [False, False, False, True, True, True, True, True, True, True]
    result = ndcg_at_k([ranked], k=3)
    assert result == 0.0


def test_ndcg_empty():
    result = ndcg_at_k([], k=5)
    assert result == 0.0
