import re
from typing import Any, Literal, Mapping, Optional

SECRET_KEY_PATTERN = re.compile(r"^wsp_(live|staging)_[a-f0-9]{64}$")
PUBLIC_KEY_PATTERN = re.compile(r"^wsp_pub_(live|staging)_[a-f0-9]{64}$")

ApiKeyType = Literal["secret", "public"]


# `details.code` values the multi-stop routes return (API 3.0.0), with their HTTP
# status. The API adds codes over time: match on these, and fall back on
# `status_code` for any other.
MULTI_STOP_ERROR_STATUS: dict[str, int] = {
    "STOPS_INVALID_INPUT": 400,
    "DELIVERY_PRICING_BLOCKED": 400,
    "IDEMPOTENCY_KEY_REQUIRED": 400,
    "IDEMPOTENCY_KEY_INVALID": 400,
    "INSUFFICIENT_FUNDS": 402,
    "API_KEY_SCOPE_REQUIRED": 403,
    "QUOTE_NOT_FOUND": 404,
    "QUOTE_CONSUMED": 409,
    "QUOTE_STALE": 409,
    "CHECKOUT_LINK_UNAVAILABLE": 409,
    "IDEMPOTENCY_KEY_REUSED": 409,
    "IDEMPOTENCY_REQUEST_IN_PROGRESS": 409,
    "IDEMPOTENCY_RESPONSE_UNAVAILABLE": 409,
    "QUOTE_EXPIRED": 410,
    "TOO_MANY_STOPS": 422,
    "PACKAGE_REFS_INVALID": 422,
    "PACKAGE_NOT_FOUND": 422,
    "ADDRESS_NOT_FOUND": 422,
    "ADDRESS_OUT_OF_SERVICE_AREA": 422,
    "ADDRESS_PIN_MISMATCH": 422,
    "TIME_WINDOW_INFEASIBLE": 422,
    "ROUTE_UNREACHABLE": 422,
    "CAPACITY_EXCEEDED": 422,
    "PRICING_UNAVAILABLE": 422,
    "PACKAGE_TOO_HEAVY_FOR_TYPE": 422,
    "PACKAGE_TYPE_VEHICLE_NOT_ALLOWED": 422,
    "PACKAGE_TYPES_INCOMPATIBLE": 422,
    "NO_EQUIPPED_COURIERS": 422,
    "POD_UNAVAILABLE": 422,
    "PAYMENT_METHOD_UNAVAILABLE": 422,
    "RECIPIENT_PHONE_REQUIRED": 422,
    "MAPS_UPSTREAM_UNAVAILABLE": 503,
}

# `details.code` values the Storefront routes (`client.storefront`, API 3.1.0) return, with
# their HTTP status. Codes shared with MULTI_STOP_ERROR_STATUS have the same status in both.
# The API adds codes over time: match on these, and fall back on `status_code` for any other.
# Row results of a stock push or a product sync are not errors: read each row's `status`.
# STORE_NOT_TRADING (a store that is suspended, inactive or switched off) comes back from every
# catalogue, stock and product-sync call except `catalogue.list_stores`.
STOREFRONT_ERROR_STATUS: dict[str, int] = {
    "CONTACT_REQUIRED": 400,
    "IDEMPOTENCY_KEY_INVALID": 400,
    "IDEMPOTENCY_KEY_REQUIRED": 400,
    "INVALID_CURSOR": 400,
    "LOGIN_CODE_INVALID": 400,
    "STOPS_INVALID_INPUT": 400,
    "SHOPPER_TOKEN_INVALID": 401,
    "INSUFFICIENT_FUNDS": 402,
    "PASSWORD_LOGIN_REQUIRED": 403,
    "PHONE_REQUIRED": 403,
    "STORE_NOT_TRADING": 403,
    "BRANCH_NOT_FOUND": 404,
    "ORDER_NOT_FOUND": 404,
    "PRICE_OFFER_NOT_FOUND": 404,
    "PRODUCT_NOT_FOUND": 404,
    "QUOTE_NOT_FOUND": 404,
    "STORE_NOT_FOUND": 404,
    "IDEMPOTENCY_KEY_REUSED": 409,
    "IDEMPOTENCY_REQUEST_IN_PROGRESS": 409,
    "IDEMPOTENCY_RESPONSE_UNAVAILABLE": 409,
    "INSUFFICIENT_STOCK": 409,
    "PRICE_OFFER_CHANGED": 409,
    "PRICE_OFFER_IN_USE": 409,
    "PRICE_OFFER_UNAVAILABLE": 409,
    "RETURN_FEE_DUE": 409,
    "RETURN_IN_APP": 409,
    "RETURN_NOT_ELIGIBLE": 409,
    "RETURN_TERMS_CHANGED": 409,
    "TOTAL_CHANGED": 409,
    "QUOTE_EXPIRED": 410,
    "ADDRESS_PIN_MISMATCH": 422,
    "ADDRESS_REQUIRED": 422,
    "CURRENCY_UNAVAILABLE": 422,
    "DELIVERY_OPTIONS_INVALID": 422,
    "ITEM_REQUIRED": 422,
    "PAYMENT_UNAVAILABLE": 422,
    "PICKUP_BRANCH_MISMATCH": 422,
    "POD_UNAVAILABLE": 422,
    # 409 when the offer has ended or its reply time is over, 400 for a malformed amount, reason or note.
    "PRICE_OFFER_REFUSED": 422,
    "RETURN_URL_NOT_ALLOWED": 422,
    "LOGIN_RATE_LIMITED": 429,
    "PRICE_OFFER_LIMIT": 429,
    "PROMO_RATE_LIMITED": 429,
    "QUOTE_RATE_LIMITED": 429,
    "PAYMENT_START_FAILED": 503,
}

# `details.reason` of RECIPIENT_PHONE_REQUIRED.
DROP_CODE_UNREACHABLE = "DROP_CODE_UNREACHABLE"

_RECIPIENT_PHONE_REQUIRED = "RECIPIENT_PHONE_REQUIRED"
_DEFAULT_RECIPIENT_PHONE_FIELD = "dropoffs.recipient.phone"
_DROPOFF_INDEX = re.compile(r"^dropoffs\[([0-9]+)\]")
# Retry-After as delta-seconds; an HTTP-date is ignored.
_RETRY_AFTER = re.compile(r"[0-9]{1,6}")


def _str_or_none(value: object) -> Optional[str]:
    return value if isinstance(value, str) else None


class WaysdropError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        details: Optional[dict[str, Any]] = None,
        quota: Optional[dict[str, Any]] = None,
        path: Optional[str] = None,
        retry_after_seconds: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.details = details
        self.quota = quota
        self.path = path
        # The API's machine-readable code (details.code), e.g. PACKAGE_SIZE_REMOVED.
        self.code: Optional[str] = _str_or_none((details or {}).get("code"))
        # details.field: the request field at fault, e.g. dropoffs[2].recipient.phone.
        self.field: Optional[str] = _str_or_none((details or {}).get("field"))
        # details.reason: a finer machine reason, e.g. DROP_CODE_UNREACHABLE or COURIERS_DIFFER.
        self.reason: Optional[str] = _str_or_none((details or {}).get("reason"))
        # From the Retry-After header, when the API sent it (429, 409 IDEMPOTENCY_REQUEST_IN_PROGRESS).
        self.retry_after_seconds: Optional[int] = retry_after_seconds


class RecipientPhoneRequiredError(WaysdropError):
    """422 RECIPIENT_PHONE_REQUIRED: a drop-off that is completed only with its delivery
    code has no phone to send the code to. Add `recipient.phone` to that drop-off, or
    create with `requireDeliveryProofCode: False` when no drop-off has `payOnDelivery`.
    Nothing was charged."""

    field: str  # type: ignore[assignment]
    # Index into your `dropoffs`, or None when the field names none.
    dropoff_index: Optional[int]

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        details: Optional[dict[str, Any]] = None,
        quota: Optional[dict[str, Any]] = None,
        path: Optional[str] = None,
        retry_after_seconds: Optional[int] = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            details=details,
            quota=quota,
            path=path,
            retry_after_seconds=retry_after_seconds,
        )
        self.field = self.field or _DEFAULT_RECIPIENT_PHONE_FIELD
        match = _DROPOFF_INDEX.match(self.field)
        self.dropoff_index = int(match.group(1)) if match else None


def retry_after_header(value: Optional[str]) -> Optional[int]:
    """The seconds of a `Retry-After` header, or None (an HTTP date is ignored)."""
    if value is None or not _RETRY_AFTER.fullmatch(value.strip()):
        return None
    return int(value)


def waysdrop_error_from(
    data: object,
    *,
    status_code: int,
    reason_phrase: str = "",
    retry_after: Optional[str] = None,
) -> WaysdropError:
    """The error for an API error body: a `RecipientPhoneRequiredError` for that code,
    else a `WaysdropError`. `retry_after` is the Retry-After header value. O(1)."""
    body: Mapping[str, Any] = data if isinstance(data, dict) else {}
    message = body.get("message", reason_phrase)
    if not isinstance(message, str):
        message = str(message)
    details = body.get("details")
    details = details if isinstance(details, dict) else None
    quota = body.get("quota")
    kwargs: dict[str, Any] = {
        "status_code": body.get("statusCode", status_code),
        "details": details,
        "quota": quota if isinstance(quota, dict) else None,
        "path": _str_or_none(body.get("path")),
        "retry_after_seconds": retry_after_header(retry_after),
    }
    if (details or {}).get("code") == _RECIPIENT_PHONE_REQUIRED:
        return RecipientPhoneRequiredError(message, **kwargs)
    return WaysdropError(message, **kwargs)


def is_waysdrop_error(err: object, code: Optional[str] = None) -> bool:
    """True when `err` is a `WaysdropError`, optionally with this `code`."""
    return isinstance(err, WaysdropError) and (code is None or err.code == code)


def infer_key_type(api_key: str) -> ApiKeyType:
    # fullmatch: `$` alone also matches before a last line break.
    if PUBLIC_KEY_PATTERN.fullmatch(api_key):
        return "public"
    if SECRET_KEY_PATTERN.fullmatch(api_key):
        return "secret"
    raise ValueError(
        "Invalid API key format. Expected secret (wsp_live_/wsp_staging_) "
        "or public (wsp_pub_live_/wsp_pub_staging_) with 64 hex chars."
    )


def validate_api_key(api_key: str) -> None:
    if not SECRET_KEY_PATTERN.fullmatch(api_key) and not PUBLIC_KEY_PATTERN.fullmatch(api_key):
        raise ValueError(
            "Invalid API key format. Expected wsp_live_/wsp_staging_ or "
            "wsp_pub_live_/wsp_pub_staging_ with 64 hex chars."
        )


def infer_base_url(api_key: str) -> str:
    if "_staging_" in api_key:
        return "https://staging-api.waysdrop.com"
    if "_live_" in api_key:
        return "https://api.waysdrop.com"
    return "https://staging-api.waysdrop.com"
