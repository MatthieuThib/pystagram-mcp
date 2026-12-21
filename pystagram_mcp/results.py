import re
from typing import Any
from urllib.parse import quote, quote_plus

from pystagram.helpers.errors import (
    PystagramApiError,
    PystagramApiRequestError,
    PystagramApiTimeoutError,
    PystagramOAuthError,
    PystagramPermissionError,
    PystagramRateLimitError,
)

REDACTED = "[redacted]"
TOKEN_PARAM = re.compile(r"((?:access_token|client_secret|fb_exchange_token)=)[^&\s\"')]+")


def redact(text: str, token: str | None) -> str:
    """ Remove the access token from a text."""
    if token:
        for form in {token, quote(token, safe=""), quote_plus(token)}:
            text = text.replace(form, REDACTED)
    return TOKEN_PARAM.sub(rf"\1{REDACTED}", text)


def _clean(value: Any, token: str | None) -> Any:
    if isinstance(value, str):
        return redact(value, token)
    if isinstance(value, list):
        return [_clean(item, token) for item in value]
    if isinstance(value, dict):
        # Page URLs hold the access token.
        return {key: _clean(item, token) for key, item in value.items() if key not in ("paging", "access_token")}
    return value


def clean_result(data: Any, token: str | None) -> dict[str, Any]:
    """ Prepare the answer of the API for the model: no access token, and a cursor only if there is a next page."""
    if not isinstance(data, dict):
        return {"data": _clean(data, token)}
    result = _clean(data, token)
    paging = data.get("paging") or {}
    cursor = (paging.get("cursors") or {}).get("after")
    if paging.get("next") and cursor:
        result["next_cursor"] = cursor
    return result


def describe_error(err: PystagramApiError, token: str | None) -> str:
    """ Tell the model what happened, and what can be done about it."""
    if isinstance(err, PystagramApiTimeoutError):
        return "Instagram did not answer in time. If this was a write, check whether it succeeded before retrying."
    if not isinstance(err, PystagramApiRequestError):
        return redact(str(err), token)
    if isinstance(err, PystagramOAuthError):
        advice = "The access token is invalid or expired: ask the user to run `pystagram-mcp login`, or to replace PYSTAGRAM_ACCESS_TOKEN."
    elif isinstance(err, PystagramPermissionError):
        advice = "The access token lacks a permission, or the Meta app lacks a feature. Retrying will not help."
    elif isinstance(err, PystagramRateLimitError):
        advice = "The rate limit is reached, wait before retrying."
    else:
        advice = "Instagram rejected the request."
    details = " ".join(filter(None, [err.message, err.error_user_title, err.error_user_msg]))
    codes = f"code {err.code}" + (f", subcode {err.error_subcode}" if err.error_subcode else "")
    return redact(f"{advice} {details} ({codes})", token)
