"""Public Bedrock runtime facade.

Implementation details live in :mod:`agentic_systems._engine.providers.bedrock`; this
module retains the historical import path and the public ``BedrockRuntime``
class definition.
"""

from __future__ import annotations

import logging
import os
from typing import Dict, Optional

import boto3
from botocore.config import Config
from botocore.credentials import CredentialResolver
from botocore.session import Session
from botocore.tokens import ScopedEnvTokenProvider
from pydantic import SecretStr

from ..defaults import DEFAULT_AWS_REGION
from .bedrock.converse import _ConverseMixin
from .bedrock.identity import _IdentityMixin
from .bedrock.langgraph import _LangGraphMixin
from .bedrock.models import (
    BedrockRunResult,
    RuntimeToolCallRecord,
    RuntimeToolSpec,
    ToolEnvelope,
)
from .bedrock.tools import _ToolsMixin


def _bedrock_streaming_from_environment() -> bool:
    """Parse the canonical Bedrock streaming selector from ``.env``/environment."""

    raw = (os.getenv("BEDROCK_STREAMING") or "0").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off", ""}:
        return False
    raise ValueError(
        "BEDROCK_STREAMING must be one of 1/0, true/false, yes/no, or on/off."
    )


def _key_session(region_name: str | None, key: SecretStr) -> boto3.Session:
    """Isolate this actor's Bedrock token from ambient tokens and IAM discovery."""
    core = Session()
    core.register_component("credential_provider", CredentialResolver([]))
    core.register_component(
        "token_provider",
        ScopedEnvTokenProvider(core, environ={"AWS_BEARER_TOKEN_BEDROCK": key.get_secret_value()}),
    )
    core.set_default_client_config(Config(signature_version="bearer", ignore_configured_endpoint_urls=True))
    return boto3.Session(botocore_session=core, region_name=region_name)


class BedrockRuntime(
    _IdentityMixin,
    _ToolsMixin,
    _ConverseMixin,
    _LangGraphMixin,
):
    """Bedrock-first runtime with a stable public API."""

    def __init__(
        self,
        *,
        model_id: str,
        region_name: Optional[str] = None,
        max_tokens_default: int = 800,
        temperature_default: float = 0.0,
        logger_name: str = "agentic_systems",
        session=None,
        api_key: SecretStr | None = None,
    ) -> None:
        self.model_id = model_id
        self.max_tokens_default = max_tokens_default
        self.temperature_default = temperature_default

        self.logger = logging.getLogger(logger_name)
        if not self.logger.handlers:
            logging.basicConfig(
                level=logging.INFO, format="%(levelname)s - %(message)s"
            )

        if api_key is not None:
            if session is not None:
                raise ValueError("Bedrock session and api_key are mutually exclusive")
            self.session = _key_session(region_name, api_key)
            self.auth_mode = "bedrock-api-key"
        else:
            self.session = session if session is not None else boto3.Session(region_name=region_name)
            bearer = (os.getenv("AWS_BEARER_TOKEN_BEDROCK") or "").strip()
            self.auth_mode = "bedrock-api-key" if session is None and bearer else "aws-credential-chain"
        self.streaming = _bedrock_streaming_from_environment()
        self.region_name = (
            self.session.region_name
            or os.getenv("AWS_REGION")
            or os.getenv("AWS_DEFAULT_REGION")
            or DEFAULT_AWS_REGION
        )

        # A first strict schema compilation can take about 90 seconds. Keep the
        # transport alive for it; the caller's scheduler still owns its deadline.
        client_kwargs: dict[str, object] = {
            "region_name": self.region_name,
            "config": Config(read_timeout=120),
        }
        if self.auth_mode == "aws-credential-chain":
            # Botocore treats an existing but empty AWS_BEARER_TOKEN_BEDROCK as
            # a bearer-token signal. Agentic Systems defines an empty .env value
            # as IAM mode, so force SigV4 without mutating canonical config.
            client_kwargs["config"] = Config(signature_version="v4", read_timeout=120)

        self.runtime = self.session.client("bedrock-runtime", **client_kwargs)
        self.bedrock = self.session.client("bedrock", **client_kwargs)
        self.sts = (
            None
            if self.auth_mode == "bedrock-api-key"
            else self.session.client("sts", **client_kwargs)
        )
        self._tools: Dict[str, RuntimeToolSpec] = {}


__all__ = [
    "BedrockRuntime",
    "BedrockRunResult",
    "RuntimeToolCallRecord",
    "RuntimeToolSpec",
    "ToolEnvelope",
]
