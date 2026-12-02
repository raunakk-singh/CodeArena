import ipaddress
import json
import math
import re
import socket
import threading
import time
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from .config import settings


LANGUAGE_PATTERNS = {
    "javascript": re.compile(r"^JavaScript(?:\s|\()", re.I),
    "typescript": re.compile(r"^TypeScript(?:\s|\()", re.I),
    "python": re.compile(r"^Python(?:\s|\()", re.I),
    "java": re.compile(r"^Java(?:\s|\()", re.I),
    "cpp": re.compile(r"^C\+\+(?:\s|\()", re.I),
    "c": re.compile(r"^C(?:\s|\()", re.I),
    "go": re.compile(r"^Go(?:\s|\()", re.I),
    "rust": re.compile(r"^Rust(?:\s|\()", re.I),
}

_language_ids_cache: Optional[dict[str, int]] = None
_language_ids_lock = threading.Lock()


class Judge0Error(RuntimeError):
    pass


def _base_url() -> str:
    base_url = (settings.judge0_base_url or settings.judge0_api_url).strip().rstrip("/")
    parsed = urlparse(base_url)
    if not parsed.hostname:
        raise Judge0Error("JUDGE0_BASE_URL must be an absolute URL.")
    if parsed.scheme == "https":
        return base_url
    if parsed.scheme == "http":
        hostname = parsed.hostname.lower()
        try:
            local_or_private = ipaddress.ip_address(hostname).is_private
        except ValueError:
            local_or_private = hostname == "localhost" or "." not in hostname
        if local_or_private:
            return base_url
    raise Judge0Error("JUDGE0_BASE_URL must use HTTPS except for a local Judge0 host.")


def _timeout() -> float:
    value = settings.judge0_timeout
    if not math.isfinite(value) or value <= 0 or value > 120:
        raise Judge0Error("JUDGE0_TIMEOUT must be greater than 0 and at most 120 seconds.")
    return value


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if settings.judge0_auth_token:
        headers["X-Auth-Token"] = settings.judge0_auth_token
    if settings.judge0_auth_user:
        headers["X-Auth-User"] = settings.judge0_auth_user
    if settings.judge0_api_key:
        headers["X-RapidAPI-Key"] = settings.judge0_api_key
    if settings.judge0_api_host:
        headers["X-RapidAPI-Host"] = settings.judge0_api_host
    return headers


def _request(
    url: str,
    payload: Optional[dict[str, Any]] = None,
    timeout: Optional[float] = None,
) -> Any:
    headers = _headers()
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")

    request = Request(url, data=body, headers=headers)
    try:
        with urlopen(request, timeout=timeout or _timeout()) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise Judge0Error(f"Judge0 returned HTTP {error.code}.") from error
    except (URLError, socket.timeout, TimeoutError) as error:
        raise Judge0Error("The Judge0 service could not be reached before the request timeout.") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise Judge0Error("Judge0 returned an invalid response.") from error

    if not isinstance(result, (dict, list)):
        raise Judge0Error("Judge0 returned an invalid response.")
    if isinstance(result, dict) and result.get("error"):
        raise Judge0Error("Judge0 rejected the execution request.")
    return result


def _configured_language_ids() -> Optional[dict[str, int]]:
    raw_ids = settings.judge0_language_ids
    if not raw_ids:
        return None
    try:
        parsed = json.loads(raw_ids)
    except json.JSONDecodeError as error:
        raise Judge0Error("JUDGE0_LANGUAGE_IDS must be a JSON object.") from error
    if not isinstance(parsed, dict) or set(parsed) != set(LANGUAGE_PATTERNS):
        raise Judge0Error(
            "JUDGE0_LANGUAGE_IDS must configure exactly the eight supported languages."
        )
    if any(type(value) is not int or value <= 0 for value in parsed.values()):
        raise Judge0Error("JUDGE0_LANGUAGE_IDS values must be positive integer language IDs.")
    return parsed


def _discover_language_ids() -> dict[str, int]:
    global _language_ids_cache
    configured = _configured_language_ids()
    if configured is not None:
        return configured
    if _language_ids_cache is not None:
        return _language_ids_cache

    with _language_ids_lock:
        if _language_ids_cache is not None:
            return _language_ids_cache
        response = _request(f"{_base_url()}/languages")
        if not isinstance(response, list):
            raise Judge0Error("Judge0 returned an invalid language catalog.")

        discovered: dict[str, int] = {}
        for item in response:
            if not isinstance(item, dict):
                continue
            language_id = item.get("id")
            name = item.get("name")
            if type(language_id) is not int or not isinstance(name, str):
                continue
            for language, pattern in LANGUAGE_PATTERNS.items():
                if pattern.match(name):
                    discovered[language] = max(discovered.get(language, 0), language_id)

        missing = sorted(set(LANGUAGE_PATTERNS) - set(discovered))
        if missing:
            raise Judge0Error(
                "The configured Judge0 instance does not expose supported languages: "
                + ", ".join(missing)
            )
        _language_ids_cache = discovered
        return discovered


def clear_language_cache() -> None:
    global _language_ids_cache
    _language_ids_cache = None


def execute_code(
    source_code: str,
    language: str,
    stdin: str,
    time_limit: Optional[float] = None,
    memory_limit: Optional[int] = None,
) -> dict[str, Any]:
    if language not in LANGUAGE_PATTERNS:
        raise Judge0Error("The selected programming language is not supported.")
    if time_limit is not None and (
        not math.isfinite(time_limit) or not 0 < time_limit <= 30
    ):
        raise Judge0Error("The problem time limit must be between 0 and 30 seconds.")
    if memory_limit is not None and not 0 < memory_limit <= 1048576:
        raise Judge0Error("The problem memory limit must be at most 1 GiB.")

    request_timeout = _timeout()
    language_id = _discover_language_ids()[language]
    payload: dict[str, Any] = {
        "source_code": source_code,
        "language_id": language_id,
        "stdin": stdin,
    }
    if time_limit is not None:
        payload["cpu_time_limit"] = time_limit
        payload["wall_time_limit"] = min(120, max(time_limit * 2, time_limit + 1))
    if memory_limit is not None:
        payload["memory_limit"] = memory_limit

    query = urlencode({"base64_encoded": "false", "wait": "false"})
    started_at = time.monotonic()
    result = _request(
        f"{_base_url()}/submissions?{query}",
        payload,
        timeout=request_timeout,
    )
    if not isinstance(result, dict):
        raise Judge0Error("Judge0 returned an invalid submission response.")

    status = result.get("status")
    token = result.get("token")
    if not isinstance(status, dict):
        raise Judge0Error("Judge0 returned an incomplete submission response.")
    if status.get("id") not in (None, 1, 2):
        return result
    if not isinstance(token, str) or not token:
        raise Judge0Error("Judge0 returned no submission token.")

    poll_url = f"{_base_url()}/submissions/{quote(token, safe='')}?base64_encoded=false"
    while True:
        remaining = request_timeout - (time.monotonic() - started_at)
        if remaining <= 0:
            raise Judge0Error("Judge0 execution exceeded JUDGE0_TIMEOUT.")
        time.sleep(min(0.5, remaining))
        remaining = request_timeout - (time.monotonic() - started_at)
        if remaining <= 0:
            raise Judge0Error("Judge0 execution exceeded JUDGE0_TIMEOUT.")
        result = _request(poll_url, timeout=min(remaining, 10.0))
        if not isinstance(result, dict):
            raise Judge0Error("Judge0 returned an invalid polling response.")
        status = result.get("status")
        if not isinstance(status, dict):
            raise Judge0Error("Judge0 returned an incomplete execution result.")
        if status.get("id") not in (None, 1, 2):
            return result
