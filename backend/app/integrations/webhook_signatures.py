import hashlib
import hmac


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    provided = signature.strip()
    if provided.startswith("sha256="):
        provided = provided[7:]
    if len(provided) != 64 or not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided.lower())
