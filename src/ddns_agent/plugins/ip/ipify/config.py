from pydantic import BaseModel, ConfigDict


class IpifyConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )