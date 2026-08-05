from pydantic import BaseModel, ConfigDict


class EchoIPConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    timeout_seconds: float = 10.0
    host: str = "https://ifconfig.co/"
