from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IPInfoConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    api: Literal["lite", "core"] = "lite"
    token: str = Field(min_length=1)
    timeout_seconds: float = 10.0