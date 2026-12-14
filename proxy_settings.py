from __future__ import annotations

import os
import random
import string
from pathlib import Path
from urllib.parse import quote

_ROOT = Path(__file__).resolve().parent


def _load_dotenv() -> None:
    env_path = _ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv()


def _rotate_ip_enabled() -> bool:
    return os.getenv("OXYLABS_ROTATE_IP", "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )


def _user_with_session(user: str) -> str:
    base = user.split("-sessid-")[0] if "-sessid-" in user else user
    if not _rotate_ip_enabled():
        return user if "-sessid-" in user else base
    sid = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{base}-sessid-{sid}"


def oxylabs_proxy_url() -> str | None:
    if os.getenv("OXYLABS_ENABLED", "0").strip().lower() in ("0", "false", "no"):
        return None
    if os.getenv("OXYLABS_PROXY_URL", "").strip():
        return os.getenv("OXYLABS_PROXY_URL", "").strip()
    user = os.getenv("OXYLABS_USER", "").strip()
    password = os.getenv("OXYLABS_PASSWORD", "").strip()
    host = os.getenv("OXYLABS_HOST", "pr.oxylabs.io").strip()
    port = os.getenv("OXYLABS_PORT", "7777").strip()
    cc = os.getenv("OXYLABS_CC", "").strip().lower()
    if not user or not password:
        return None
    if "-sessid-" in user:
        user = user.split("-sessid-")[0]
    if cc and cc != "any" and "-cc-" not in user:
        user = f"{user}-cc-{cc}"
    user = _user_with_session(user)
    scheme = os.getenv("OXYLABS_SCHEME", "https").strip().lower() or "https"
    if scheme not in ("http", "https"):
        scheme = "https"
    auth = f"{quote(user, safe='')}:{quote(password, safe='')}"
    return f"{scheme}://{auth}@{host}:{port}"


def get_proxies() -> dict[str, str] | None:
    url = oxylabs_proxy_url()
    if not url:
        return None
    return {"http": url, "https": url}