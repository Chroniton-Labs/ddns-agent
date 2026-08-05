from pydantic import BaseModel, ConfigDict


class DotenvSecretsConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    path: str