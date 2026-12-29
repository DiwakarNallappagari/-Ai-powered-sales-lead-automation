import json
import logging

from app.core.logging import JsonFormatter, redact_string, redact_value, request_id_ctx


def test_redact_string_scrubs_secrets_and_db_passwords() -> None:
    raw = (
        "Failed calling sk-ant-api03-abcdef123456 on "
        "postgresql+psycopg://postgres:supersecret@localhost:5432/db"
    )
    cleaned = redact_string(raw)
    assert "abcdef123456" not in cleaned
    assert "supersecret" not in cleaned
    assert "sk-ant-[REDACTED]" in cleaned
    assert "postgresql+psycopg://postgres:[REDACTED]@localhost:5432/db" in cleaned


def test_redact_value_handles_nested_dicts() -> None:
    data = {
        "api_key": "secret-value",
        "nested": {"webhook_signature": "abc123", "safe_field": "ok"},
    }
    redacted = redact_value(None, data)
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["nested"]["webhook_signature"] == "[REDACTED]"
    assert redacted["nested"]["safe_field"] == "ok"


def test_json_formatter_outputs_structured_record() -> None:
    formatter = JsonFormatter()
    token = request_id_ctx.set("req-123")
    try:
        record = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Test message with sk-ant-secret99",
            args=(),
            exc_info=None,
        )
        record.webhook_secret = "should-not-appear"
        rendered = json.loads(formatter.format(record))
    finally:
        request_id_ctx.reset(token)

    assert rendered["request_id"] == "req-123"
    assert rendered["level"] == "INFO"
    assert "secret99" not in rendered["message"]
    assert rendered["webhook_secret"] == "[REDACTED]"
