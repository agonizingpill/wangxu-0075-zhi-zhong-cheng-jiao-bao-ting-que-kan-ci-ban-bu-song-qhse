"""Typed morning delivery, missing issue and refill dispatch evidence."""
from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Code = Annotated[str, Field(min_length=2,max_length=55,pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]+$")]


class Block(StrEnum):
    DAWN = "dawn"
    NOON = "noon"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MorningInput(Input):
    count_ref: Code
    received_serials: list[Code] = Field(max_length=150)


class MissingInput(Input):
    original_serial: Code
    report_ref: Code


class RunningHistory(Input):
    service_day: date
    arrival_block: Block
    missing_count: int = Field(ge=0,le=150)


class RefillLine(Input):
    original_serial: Code
    replacement_serial: Code


class DispatchInput(Input):
    forecast_job: int = Field(gt=0)
    copies: list[RefillLine] = Field(min_length=1,max_length=150)


class AcceptInput(Input):
    replacement_serial: Code
    acceptance_ref: Code
    received_at: AwareDatetime
