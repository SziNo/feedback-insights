"""Configuration, only from environment variables.

The platform injects every value (the database password from Secrets Manager) as an
environment variable, so the app reads nothing else: no .env file, no config file.
Locally, `uv run --env-file .env` or compose's `env_file` fill the environment.
"""

from ipaddress import IPv4Network, IPv6Network, ip_network
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

type Network = IPv4Network | IPv6Network

# Private and loopback ranges: in the cluster the load balancer and the ingress
# have such addresses; a public address never sits in front of the app.
DEFAULT_TRUSTED_PROXIES = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8,fc00::/7,::1/128"


class AiSettings(BaseSettings):
    """The AI part alone: the eval command needs it, and no database."""

    model_config = SettingsConfigDict(
        # Environment variables only; unknown variables are ignored because the
        # pod's environment also holds Kubernetes' own variables.
        env_file=None,
        extra="ignore",
        frozen=True,
    )

    # Which provider tags the items. Only "fake" until the Bedrock provider (A6).
    ai_provider: Literal["fake"] = "fake"
    # E-mail addresses and phone numbers become [email] and [phone] before a
    # text goes to the provider. On unless someone turns it off on purpose.
    mask_pii: bool = True
    # Items per provider call: fewer calls, a lower cost per item with Bedrock;
    # small enough that one bad answer does not waste much.
    ai_batch_size: int = Field(default=10, ge=1, le=20)

    # Here, not in Settings, because every command logs, the eval too.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


class Settings(AiSettings):
    db_host: str
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str
    db_user: str
    db_password: SecretStr
    # RDS requires TLS; the local MySQL container has no certificate set up.
    db_tls: bool = False
    # Path to the CA bundle (e.g. the RDS bundle mounted into the pod). Without
    # it, the system's CA store is used.
    db_tls_ca_path: Path | None = None

    # Comma-separated CIDRs whose X-Forwarded-For header is believed.
    # NoDecode: the value is a plain comma list, not JSON.
    trusted_proxy_cidrs: Annotated[tuple[Network, ...], NoDecode] = Field(
        default=tuple(ip_network(c) for c in DEFAULT_TRUSTED_PROXIES.split(","))
    )

    # The session cookie is sent only over HTTPS. Only the local compose turns it
    # off, because it serves plain http on localhost.
    cookie_secure: bool = True
    # A session ends after this long without a request, and in any case this long
    # after the login.
    session_idle_minutes: int = Field(default=120, ge=5, le=24 * 60)
    session_max_hours: int = Field(default=12, ge=1, le=7 * 24)

    # The largest CSV an import accepts, in bytes and in data rows. The whole file
    # is held in memory during the import (it is parsed twice: checked, then
    # written), so the byte limit is also the memory bound per import. The
    # sample's 4,000 rows are about 0.6 MB.
    import_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    import_max_rows: int = Field(default=50_000, ge=1, le=500_000)

    port: int = Field(default=8080, ge=1, le=65535)

    @field_validator("trusted_proxy_cidrs", mode="before")
    @classmethod
    def _split_cidrs(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(ip_network(part.strip()) for part in value.split(",") if part.strip())
        return value

    @field_validator("db_tls_ca_path")
    @classmethod
    def _ca_must_exist(cls, value: Path | None) -> Path | None:
        # Fail at start, not at the first query, if the mounted bundle is missing.
        if value is not None and not value.is_file():
            raise ValueError(f"file not found: {value}")
        return value

    @property
    def database_url(self) -> URL:
        # URL.create escapes the password itself, so special characters from a
        # generated secret cannot break the URL.
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )
