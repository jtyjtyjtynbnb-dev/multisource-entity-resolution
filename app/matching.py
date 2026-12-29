"""Deterministic, explainable record-matching primitives.

The module deliberately has no web or storage dependencies so the scoring
behaviour can be tested in isolation and swapped later (for example for a
probabilistic matcher) without touching the HTTP layer.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Iterable

_WHITESPACE = re.compile(r"\s+")

_EXACT = "exact"
_JARO_WINKLER = "jaro_winkler"
SUPPORTED_METHODS = (_EXACT, _JARO_WINKLER)

# Jaro-Winkler scores above this level are treated as a field-level hit.
# The total score is still what drives the high/review/low decision.
FUZZY_FIELD_HIT = 0.85


def normalize(value: Any) -> str:
    """Return a comparison-friendly representation of a cell.

    Full-width characters are folded to their half-width form, whitespace is
    collapsed, surrounding spaces are removed and case is folded.  Empty and
    null cells both become the empty string.
    """

    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value))
    return _WHITESPACE.sub(" ", text).strip().casefold()


def display_value(value: Any) -> str:
    """Return a stable human-readable string, preserving original casing."""

    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _jaro(left: str, right: str) -> float:
    """Compute Jaro similarity for two already-normalized strings."""

    if left == right:
        return 1.0 if left else 0.0
    if not left or not right:
        return 0.0

    window = max(len(left), len(right)) // 2 - 1
    window = max(window, 0)

    left_matched = [False] * len(left)
    right_matched = [False] * len(right)
    matches = 0

    for index, character in enumerate(left):
        start = max(0, index - window)
        end = min(index + window + 1, len(right))
        for candidate in range(start, end):
            if not right_matched[candidate] and character == right[candidate]:
                left_matched[index] = True
                right_matched[candidate] = True
                matches += 1
                break

    if not matches:
        return 0.0

    left_sequence = [char for char, matched in zip(left, left_matched) if matched]
    right_sequence = [char for char, matched in zip(right, right_matched) if matched]
    mismatches = sum(a != b for a, b in zip(left_sequence, right_sequence))
    transpositions = mismatches / 2

    return (
        matches / len(left)
        + matches / len(right)
        + (matches - transpositions) / matches
    ) / 3


def jaro_winkler(left: Any, right: Any) -> float:
    """Compare two values with the Jaro-Winkler similarity.

    A prefix bonus (up to four characters) is applied only when the Jaro score
    is above 0.7, which is the conventional Winkler adjustment.
    """

    a, b = normalize(left), normalize(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    score = _jaro(a, b)
    if score <= 0.7:
        return score

    prefix = 0
    for left_char, right_char in zip(a[:4], b[:4]):
        if left_char != right_char:
            break
        prefix += 1
    return score + prefix * 0.1 * (1 - score)


@dataclass(frozen=True)
class FieldRule:
    """One mapped pair of fields and how it contributes to the total score."""

    left: str
    right: str
    method: str = _JARO_WINKLER
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.left or not self.right:
            raise ValueError("字段规则必须同时指定左右字段")
        if self.method not in SUPPORTED_METHODS:
            raise ValueError(f"不支持的匹配方法: {self.method}")
        if self.weight <= 0:
            raise ValueError("字段权重必须大于 0")


@dataclass(frozen=True)
class MatchConfig:
    rules: list[FieldRule]
    high_threshold: float = 0.86
    review_threshold: float = 0.65

    def __post_init__(self) -> None:
        if not self.rules:
            raise ValueError("至少需要一条字段规则")
        if not 0 <= self.review_threshold <= 1 or not 0 <= self.high_threshold <= 1:
            raise ValueError("阈值必须位于 0 到 1 之间")
        if self.high_threshold <= self.review_threshold:
            raise ValueError("高置信阈值必须大于复核阈值")
        left_fields = [rule.left for rule in self.rules]
        duplicates = {field for field in left_fields if left_fields.count(field) > 1}
        if duplicates:
            joined = "、".join(sorted(duplicates))
            raise ValueError(f"同一左侧字段不能重复配置: {joined}")
        if sum(rule.weight for rule in self.rules) <= 0:
            raise ValueError("字段规则权重之和必须大于 0")


@dataclass(frozen=True)
class FieldEvidence:
    """Auditable explanation of how one field pair was compared."""

    similarity: float
    matched: bool
    method: str
    weight: float
    contribution: float
    left_value: str
    right_value: str
    right_field: str


@dataclass(frozen=True)
class MatchEvidence:
    score: float
    band: str
    fields: dict[str, FieldEvidence]


def classify_score(score: float, high_threshold: float, review_threshold: float) -> str:
    """Map a total score to the high / review / low confidence band."""

    if score >= high_threshold:
        return "high"
    if score >= review_threshold:
        return "review"
    return "low"


def _field_similarity(left: Any, right: Any, method: str) -> float:
    left_normalized = normalize(left)
    right_normalized = normalize(right)
    if method == _EXACT:
        return 1.0 if left_normalized and left_normalized == right_normalized else 0.0
    if method == _JARO_WINKLER:
        return jaro_winkler(left, right)
    raise ValueError(f"不支持的匹配方法: {method}")


def compare_records(
    left: dict[str, Any],
    right: dict[str, Any],
    config: MatchConfig,
) -> MatchEvidence:
    """Score one candidate pair and return field-level evidence."""

    total_weight = sum(rule.weight for rule in config.rules)
    weighted_score = 0.0
    evidence: dict[str, FieldEvidence] = {}

    for rule in config.rules:
        similarity = _field_similarity(
            left.get(rule.left), right.get(rule.right), rule.method
        )
        contribution = similarity * rule.weight / total_weight
        weighted_score += contribution
        matched = (
            similarity >= 1.0
            if rule.method == _EXACT
            else similarity >= FUZZY_FIELD_HIT
        )
        evidence[rule.left] = FieldEvidence(
            similarity=round(similarity, 6),
            matched=matched,
            method=rule.method,
            weight=rule.weight,
            contribution=round(contribution, 6),
            left_value=display_value(left.get(rule.left)),
            right_value=display_value(right.get(rule.right)),
            right_field=rule.right,
        )

    score = round(min(max(weighted_score, 0.0), 1.0), 6)
    return MatchEvidence(
        score=score,
        band=classify_score(score, config.high_threshold, config.review_threshold),
        fields=evidence,
    )


def generate_candidates(
    left_rows: Iterable[dict[str, Any]],
    right_rows: Iterable[dict[str, Any]],
    blocking_field: str,
    max_candidate_pairs: int = 20_000,
) -> list[tuple[int, int]]:
    """Generate candidate pairs that share a normalized blocking key.

    Row indices are returned instead of source ids so datasets without an
    ``id`` column work too, and duplicate ids cannot silently merge records.
    """

    if max_candidate_pairs <= 0:
        raise ValueError("候选对上限必须大于 0")

    right_index: dict[str, list[int]] = {}
    for index, row in enumerate(right_rows):
        key = normalize(row.get(blocking_field))
        if key:
            right_index.setdefault(key, []).append(index)

    candidates: list[tuple[int, int]] = []
    for left_index, row in enumerate(left_rows):
        key = normalize(row.get(blocking_field))
        if not key:
            continue
        for right_index_value in right_index.get(key, []):
            candidates.append((left_index, right_index_value))
            if len(candidates) > max_candidate_pairs:
                raise ValueError(
                    f"候选对超过 {max_candidate_pairs:,} 条，请换用选择性更高的阻塞字段"
                )
    return candidates
