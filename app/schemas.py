"""Pydantic request contracts for the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .matching import SUPPORTED_METHODS


class FieldRuleInput(BaseModel):
    left: str = Field(min_length=1, max_length=120)
    right: str = Field(min_length=1, max_length=120)
    method: Literal["exact", "jaro_winkler"] = "jaro_winkler"
    weight: float = Field(default=1.0, gt=0, le=1000)

    @field_validator("left", "right")
    @classmethod
    def _strip_field(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("字段名不能为空")
        return stripped

    @field_validator("method")
    @classmethod
    def _check_method(cls, value: str) -> str:
        if value not in SUPPORTED_METHODS:
            raise ValueError("仅支持 exact 或 jaro_winkler")
        return value


class RunInput(BaseModel):
    left_dataset_id: str = Field(min_length=1)
    right_dataset_id: str = Field(min_length=1)
    blocking_field: str = Field(min_length=1, max_length=120)
    rules: list[FieldRuleInput] = Field(min_length=1, max_length=20)
    high_threshold: float = Field(default=0.86, ge=0, le=1)
    review_threshold: float = Field(default=0.65, ge=0, le=1)

    @field_validator("blocking_field")
    @classmethod
    def _strip_blocking(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("阻塞字段不能为空")
        return stripped

    @model_validator(mode="after")
    def _check_configuration(self) -> "RunInput":
        if self.high_threshold <= self.review_threshold:
            raise ValueError("高置信阈值必须大于复核阈值")

        left_fields = [rule.left for rule in self.rules]
        duplicates = {
            field for field in left_fields if left_fields.count(field) > 1
        }
        if duplicates:
            joined = "、".join(sorted(duplicates))
            raise ValueError(f"同一左侧字段不能重复配置: {joined}")
        return self


class ReviewInput(BaseModel):
    decision: Literal["confirm", "reject"]
    reason: str = Field(min_length=2, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip_reason(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 2:
            raise ValueError("复核理由至少需要 2 个字符")
        return stripped
