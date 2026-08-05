from pydantic import BaseModel, ConfigDict


class FileSecretsConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    directory: str
    strip: bool = True