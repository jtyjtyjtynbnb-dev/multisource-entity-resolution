from __future__ import annotations

import pytest

from app.matching import (
    FieldRule,
    MatchConfig,
    classify_score,
    compare_records,
    generate_candidates,
    jaro_winkler,
    normalize,
)


def test_normalize_folds_width_case_and_whitespace() -> None:
    assert normalize("  Ａlice \t Smith ") == "alice smith"
    assert normalize(None) == ""
    assert normalize("   ") == ""


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("MARTHA", "MARHTA", 0.9611),
        ("DIXON", "DICKSONX", 0.8133),
        ("张三", "张三", 1.0),
        ("", "abc", 0.0),
        ("abc", "xyz", 0.0),
        ("Alice", "alice", 1.0),
    ],
)
def test_jaro_winkler_known_pairs(left: str, right: str, expected: float) -> None:
    assert jaro_winkler(left, right) == pytest.approx(expected, abs=1e-3)


def test_weighted_evidence_and_band() -> None:
    config = MatchConfig(
        rules=[
            FieldRule("name", "full_name", "jaro_winkler", 0.7),
            FieldRule("phone", "mobile", "exact", 0.3),
        ]
    )
    evidence = compare_records(
        {"name": "张三", "phone": "13800138000"},
        {"full_name": "张三", "mobile": "13800138000"},
        config,
    )
    assert evidence.score == pytest.approx(1.0)
    assert evidence.band == "high"
    assert evidence.fields["name"].similarity == pytest.approx(1.0)
    assert evidence.fields["phone"].matched is True
    assert evidence.fields["phone"].right_field == "mobile"
    assert evidence.fields["phone"].contribution == pytest.approx(0.3)


def test_exact_empty_values_do_not_match() -> None:
    config = MatchConfig(
        rules=[FieldRule("email", "email", "exact", 1.0)],
    )
    evidence = compare_records({"email": ""}, {"email": ""}, config)
    assert evidence.fields["email"].similarity == 0.0
    assert evidence.fields["email"].matched is False


def test_score_bands_are_stable_at_boundaries() -> None:
    assert classify_score(0.86, 0.86, 0.65) == "high"
    assert classify_score(0.65, 0.86, 0.65) == "review"
    assert classify_score(0.6499, 0.86, 0.65) == "low"


def test_blocking_returns_row_indices_and_enforces_limit() -> None:
    left = [
        {"email": " A@EXAMPLE.COM "},
        {"email": "b@example.com"},
        {"email": ""},
    ]
    right = [{"email": "a@example.com"}, {"email": "c@example.com"}]
    assert generate_candidates(left, right, "email") == [(0, 0)]
    with pytest.raises(ValueError, match="上限"):
        generate_candidates(left, right, "email", max_candidate_pairs=0)


def test_duplicate_left_rules_are_rejected() -> None:
    with pytest.raises(ValueError, match="重复"):
        MatchConfig(
            rules=[
                FieldRule("name", "full_name"),
                FieldRule("name", "alias"),
            ]
        )
