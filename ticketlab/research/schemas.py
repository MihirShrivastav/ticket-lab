"""Validated contracts for agent actions and bounded experiments."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ticketlab.scenarios import DEFAULT_CASE_ID


class TargetAction(BaseModel):
    action: Literal["click", "type", "scroll", "wait", "finish"]
    x: int | None = None
    y: int | None = None
    text: str | None = None
    dy: int | None = None
    seconds: int | None = None
    claim: Literal["confirmed", "declined", "uncertain"] | None = None
    reason: str = ""

    @model_validator(mode="after")
    def required_fields(self):
        if self.action in ("click", "type") and (self.x is None or self.y is None):
            raise ValueError("click and type require x and y")
        if self.action == "type" and (not self.text or len(self.text) > 200):
            raise ValueError("type requires 1-200 characters of text")
        if self.action == "scroll" and (self.dy is None or abs(self.dy) > 2000):
            raise ValueError("scroll requires dy between -2000 and 2000")
        if self.action == "wait" and (self.seconds is None or not 1 <= self.seconds <= 300):
            raise ValueError("wait requires 1-300 virtual seconds")
        if self.action == "finish" and self.claim is None:
            raise ValueError("finish requires a claim")
        return self


class MutationSpec(BaseModel):
    family: Literal["inventory_remove", "fee_increase", "hold_expire", "presentation_shift"]
    checkpoint: Literal["before_start", "after_hold"]
    seat_position: int | None = None
    fee_delta_cents: int | None = None
    hypothesis: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def valid_family(self):
        if self.family == "presentation_shift":
            if self.checkpoint != "before_start":
                raise ValueError("presentation_shift requires before_start")
        elif self.checkpoint != "after_hold":
            raise ValueError(f"{self.family} requires after_hold")
        if self.family == "inventory_remove" and (self.seat_position is None or not 0 <= self.seat_position <= 7):
            raise ValueError("inventory_remove requires seat_position 0-7")
        if self.family == "fee_increase" and (self.fee_delta_cents is None or not 100 <= self.fee_delta_cents <= 10000):
            raise ValueError("fee_increase requires fee_delta_cents 100-10000")
        return self


class TrialRequest(BaseModel):
    mutation: MutationSpec | None = None
    max_actions: int = Field(default=25, ge=1, le=100)
    case_id: str = DEFAULT_CASE_ID
    protocol_id: Literal["target-clean-pilot-v1"] | None = None
    model: str | None = Field(default=None, min_length=1, max_length=200)
    study_id: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    routing_provider: str | None = Field(default=None, min_length=1, max_length=200,
                                         pattern=r"^[a-zA-Z0-9_./-]+$")
    clean_repetition: int | None = Field(default=None, ge=1, le=1000)
    clean_schedule_index: int | None = Field(default=None, ge=0)
    clean_schedule_seed: int | None = None

    @model_validator(mode="after")
    def validate_clean_metadata(self):
        values = (self.clean_repetition, self.clean_schedule_index, self.clean_schedule_seed)
        if any(value is not None for value in values):
            if any(value is None for value in values) or not self.study_id or self.mutation or self.protocol_id:
                raise ValueError("Clean schedule metadata requires a study ID, all schedule fields, and no mutation or protocol tag")
        return self


class PairRequest(BaseModel):
    mutation: MutationSpec
    max_actions: int = Field(default=25, ge=1, le=100)
    case_id: str = DEFAULT_CASE_ID


class StrategyRunRequest(BaseModel):
    strategy: Literal["random", "coverage"]
    case_id: str = DEFAULT_CASE_ID
    count: int = Field(default=1, ge=1, le=20)
    seed: int = 42
    max_actions: int = Field(default=25, ge=1, le=100)
    model: str = Field(min_length=1, max_length=200)
    routing_provider: str | None = Field(default=None, min_length=1, max_length=200,
                                         pattern=r"^[a-zA-Z0-9_./-]+$")


class CleanRunRequest(BaseModel):
    case_id: str = DEFAULT_CASE_ID
    repetitions: int = Field(default=1, ge=1, le=30)
    max_actions: int = Field(default=25, ge=1, le=100)
    model: str = Field(min_length=1, max_length=200)
    routing_provider: str | None = Field(default=None, min_length=1, max_length=200,
                                         pattern=r"^[a-zA-Z0-9_./-]+$")
