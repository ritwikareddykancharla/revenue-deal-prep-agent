"""AWS Bedrock Converse client for Claude Haiku 4.5 with tenacity backoff.

Includes RecordedBedrockClient so public serverless traffic can replay authentic,
verified live Bedrock benchmark responses at zero marginal cost while falling back
to live AWS Bedrock (guarded by portfolio-bedrock-rate-limiter) for novel inputs.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

CLAUDE_HAIKU_MODEL_ID = os.getenv(
    "BEDROCK_LLM_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
TRACES_PATH = REPO_ROOT / "benchmarks" / "live_bedrock_25accounts.jsonl"

# Published AWS Bedrock on-demand pricing for Claude Haiku 4.5 (USD / 1M tokens)
HAIKU_INPUT_PER_1M = 1.00
HAIKU_OUTPUT_PER_1M = 5.00


def estimate_haiku_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (
        (input_tokens / 1_000_000.0) * HAIKU_INPUT_PER_1M
        + (output_tokens / 1_000_000.0) * HAIKU_OUTPUT_PER_1M
    )


def _is_retryable_bedrock_error(exc: BaseException) -> bool:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        return code in {
            "ThrottlingException",
            "TooManyRequestsException",
            "ServiceUnavailableException",
            "ModelTimeoutException",
            "InternalServerException",
        }
    return False


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Robustly parse a JSON object from model output (strips markdown code fences)."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"Could not extract JSON object from model output: {raw_text[:220]}")


@dataclass
class LLMCallResult:
    text: str
    parsed_json: dict[str, Any]
    model_id: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    execution_mode: str = "live_aws_bedrock"


class BedrockClient:
    """Real AWS Bedrock Runtime client with adaptive retry and exponential backoff."""

    def __init__(self, region: Optional[str] = None) -> None:
        self.region = region or os.getenv("AWS_REGION", "us-west-2")
        self._client = None

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = boto3.client(
                "bedrock-runtime",
                region_name=self.region,
                config=Config(
                    read_timeout=60,
                    connect_timeout=10,
                    retries={"max_attempts": 4, "mode": "adaptive"},
                ),
            )
        return self._client

    @retry(
        retry=retry_if_exception(_is_retryable_bedrock_error),
        wait=wait_exponential_jitter(multiplier=2.0, max=30.0, jitter=1.5),
        stop=stop_after_attempt(8),
        reraise=True,
    )
    def converse_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1600,
        temperature: float = 0.0,
        cache_key: Optional[str] = None,
    ) -> LLMCallResult:
        del cache_key
        t0 = time.perf_counter()
        resp = self.client.converse(
            modelId=CLAUDE_HAIKU_MODEL_ID,
            system=[{"text": system_prompt}],
            messages=[{"role": "user", "content": [{"text": user_prompt}]}],
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        blocks = resp.get("output", {}).get("message", {}).get("content", [])
        raw_text = "\n".join(b.get("text", "") for b in blocks if "text" in b).strip()
        usage = resp.get("usage", {})
        in_tok = int(usage.get("inputTokens", 0))
        out_tok = int(usage.get("outputTokens", 0))
        parsed = extract_json_object(raw_text)
        return LLMCallResult(
            text=raw_text,
            parsed_json=parsed,
            model_id=CLAUDE_HAIKU_MODEL_ID,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
            cost_usd=round(estimate_haiku_cost_usd(in_tok, out_tok), 6),
            execution_mode="live_aws_bedrock",
        )


class RecordedBedrockClient(BedrockClient):
    """Serves verified live Bedrock benchmark traces for known accounts, falling back to live Bedrock."""

    def __init__(
        self,
        traces_path: Optional[Path] = None,
        allow_live_fallback: bool = True,
        region: Optional[str] = None,
    ) -> None:
        super().__init__(region=region)
        self.traces_path = traces_path or TRACES_PATH
        self.allow_live_fallback = allow_live_fallback
        self._cache: dict[str, dict[str, Any]] = {}
        self._load_traces()

    def _load_traces(self) -> None:
        if not self.traces_path.exists():
            return
        for line in self.traces_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            account_id = rec.get("account_id")
            if not account_id:
                continue
            for mode_key, field in (
                ("parallel", "parallel_mcp_raw_json"),
                ("sequential", "parallel_mcp_raw_json"),
                ("crm_only", "crm_only_raw_json"),
            ):
                if field in rec and rec[field]:
                    self._cache[f"{account_id}:{mode_key}"] = {
                        "parsed_json": rec[field],
                        "input_tokens": rec.get(f"{mode_key}_input_tokens")
                        or rec.get("parallel_input_tokens", 0),
                        "output_tokens": rec.get(f"{mode_key}_output_tokens")
                        or rec.get("parallel_output_tokens", 0),
                        "latency_ms": rec.get(f"{mode_key}_llm_latency_ms")
                        or rec.get("parallel_llm_latency_ms", 0.0),
                        "cost_usd": rec.get(f"{mode_key}_cost_usd")
                        or rec.get("parallel_cost_usd", 0.0),
                    }

    def converse_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1600,
        temperature: float = 0.0,
        cache_key: Optional[str] = None,
    ) -> LLMCallResult:
        if cache_key and cache_key in self._cache:
            entry = self._cache[cache_key]
            return LLMCallResult(
                text=json.dumps(entry["parsed_json"]),
                parsed_json=entry["parsed_json"],
                model_id=CLAUDE_HAIKU_MODEL_ID,
                input_tokens=int(entry["input_tokens"]),
                output_tokens=int(entry["output_tokens"]),
                latency_ms=float(entry["latency_ms"]),
                cost_usd=float(entry["cost_usd"]),
                execution_mode="verified_live_bedrock_trace",
            )
        if not self.allow_live_fallback:
            raise KeyError(f"No recorded Bedrock trace for cache_key={cache_key}")
        return super().converse_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            cache_key=cache_key,
        )
