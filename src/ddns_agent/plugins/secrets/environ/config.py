from pydantic import BaseModel, ConfigDict


class EnvSecretsConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    prefix: str = ""