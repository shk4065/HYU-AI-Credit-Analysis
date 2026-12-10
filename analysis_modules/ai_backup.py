"""Opt-in independent provider; never transmit secrets or private data by default."""
DEFAULT_BACKUP_MODEL = "openai/gpt-oss-120b"
BACKUP_MODELS = frozenset({DEFAULT_BACKUP_MODEL, "openai/gpt-oss-20b"})
BACKUP_VERSION = "2026-12-10-groq-free-v1"


def backup_model(value):
    model = str(value or DEFAULT_BACKUP_MODEL).strip()
    if model not in BACKUP_MODELS:
        raise ValueError("허용된 예비 AI 모델 설정을 확인해 주세요.")
    return model


def provider_unavailable(exc):
    # A provider failure, never a safety refusal or invalid/unauthorized request.
    return getattr(exc, "status_code", None) in (429, 500, 502, 503, 504) or type(exc).__name__ in (
        "APIConnectionError", "APITimeoutError", "TimeoutError")


def backup_completion(key, model, messages, *, json_mode=False, max_tokens=8192):
    if not isinstance(key, str) or not key.strip():
        raise ValueError("예비 AI API 키 미설정")
    from openai import OpenAI
    client = OpenAI(api_key=key.strip(), base_url="https://api.groq.com/openai/v1",
                    timeout=60, max_retries=0)
    request = {"model": backup_model(model), "messages": messages, "max_completion_tokens": min(max_tokens, 2300),
               "temperature": 0.2, "reasoning_effort": "low",
               "extra_body": {"include_reasoning": False}}
    if json_mode:
        request["response_format"] = {"type": "json_object"}
    return client.chat.completions.create(**request)


class BackupUnavailable(RuntimeError):
    def __init__(self, exc):
        super().__init__("예비 AI 요청 실패")
        self.status_code = getattr(exc, "status_code", None)
        self.original_type = type(exc).__name__
