"""Password hashing (PBKDF2 stdlib) and signed session tokens (HMAC)."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

ITERATIONS = 600_000
SESSION_TTL_SECONDS = 7 * 24 * 3600
_secret_cache = None


def get_secret() -> str:
    global _secret_cache
    if _secret_cache is None:
        _secret_cache = os.environ.get("CUSTOS_SESSION_SECRET", "").strip()
        if not _secret_cache:
            _secret_cache = secrets.token_hex(32)
            print("WARNING: CUSTOS_SESSION_SECRET not set - sessions will not "
                  "survive app restarts", flush=True)
    return _secret_cache


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, digest_hex = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_session_token(user_id: int) -> str:
    payload = {"uid": user_id, "exp": int(time.time()) + SESSION_TTL_SECONDS}
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(get_secret().encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def parse_session_token(token: str):
    try:
        body, sig = token.rsplit(".", 1)
        expected = hmac.new(
            get_secret().encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_b64decode(body))
        if int(payload["exp"]) < time.time():
            return None
        return int(payload["uid"])
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None
