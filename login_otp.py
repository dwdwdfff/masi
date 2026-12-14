from __future__ import annotations

import json
import os
import secrets

import http_tls as http_requests

from phone_utils import normalize_phone
from proxy_settings import get_proxies, oxylabs_proxy_url

API_URL = "https://api.masiapp.com/api/trpc/auth.sendLoginOtp"
IMPERSONATE = "chrome_131"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
)


def _sentry_trace() -> str:
    return f"{secrets.token_hex(16)}-{secrets.token_hex(8)}-0"


def _api_headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "content-type": "application/json",
        "accept-language": "en",
        "accept-encoding": "gzip, deflate, br, zstd",
        "origin": "https://masiapp.com",
        "referer": "https://masiapp.com/",
        "x-api-version": "1",
        "x-trpc-source": "frontend-mobile",
        "user-agent": USER_AGENT,
        "sentry-trace": _sentry_trace(),
        "priority": "u=1, i",
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "sec-ch-ua": '"Google Chrome";v="159", "Not/A)Brand";v="8", "Chromium";v="159"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }


def _request_kw() -> dict:
    timeout = float(os.getenv("LOGIN_TIMEOUT", "45"))
    kw: dict = {"timeout": timeout, "impersonate": IMPERSONATE}
    proxy = oxylabs_proxy_url()
    proxies = get_proxies()
    if proxy:
        kw["proxy"] = proxy
    elif proxies:
        kw["proxies"] = proxies
    return kw


def _blocked_by_challenge(text: str) -> bool:
    low = text.lower()
    return (
        "just a moment" in low
        or "challenges.cloudflare.com" in low
        or "cf-browser-verification" in low
    )


def send_login_otp(phone: str) -> tuple[bool, str]:
    """OTP برقم فقط — بدون تدوير جهاز أو بروفايل."""
    ip = "direct"
    payload = {"phone": normalize_phone(phone)}
    try:
        r = http_requests.post(
            API_URL,
            json=payload,
            headers=_api_headers(),
            **_request_kw(),
        )
    except Exception as e:
        return False, f"ip={ip} err={e}"

    text = r.text or ""
    if _blocked_by_challenge(text):
        return False, f"ip={ip} cloudflare_challenge"

    corr = r.headers.get("x-mass-correlation-id") or r.headers.get("X-MASS-Correlation-Id") or ""

    try:
        body = r.json()
    except json.JSONDecodeError:
        return False, f"ip={ip} HTTP {r.status_code}: {text[:100]}"

    if r.status_code == 200 and "result" in body:
        data = body.get("result", {}).get("data", {})
        cid = data.get("challengeId", "")
        api_msg = data.get("message", "")
        tail = f"ip={ip} cid={cid}"
        if corr:
            tail += f" corr={corr}"
        if api_msg:
            tail += f" msg={api_msg[:60]}"
        return True, tail

    err = body.get("error", {})
    msg = err.get("message", text[:120])
    return False, f"ip={ip} HTTP {r.status_code}: {msg}"