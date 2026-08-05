from pydantic import BaseModel, ConfigDict


class GcpCloudDnsConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    project: str
    credentials_file: str | None = None  # None -> Application Default Credentials