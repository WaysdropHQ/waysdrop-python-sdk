import re
from functools import partial
from typing import Any, Literal, Mapping, Optional, TypedDict

SECRET_KEY_PATTERN = re.compile(r"^wsp_(live|staging)_[a-f0-9]{64}$")
PUBLIC_KEY_PATTERN = re.compile(r"^wsp_pub_(live|staging)_[a-f0-9]{64}$")

ApiKeyType = Literal["secret", "public"]


class WaysdropFieldError(TypedDict):
    """One problem of a `VALIDATION_FAILED`, as `WaysdropError.errors` lists them."""

    field: str  # the path from the top of the body, query or URL: `items.0.quantity`
    message: str  # what the field must be, in English


# `details.code` values any `/api/*` call can return, with their HTTP status: the request
# can't be read, the key is refused, a limit is reached, or Waysdrop is busy.
# `err.next_step` says what to do about a refused key, a limit, `MAINTENANCE` and `SERVICE_BUSY`.
# On `client.webhooks` a refused key has the general code `UNAUTHENTICATED` or `FORBIDDEN` instead,
# with these codes in `err.reason`: see WEBHOOK_ERROR_STATUS.
COMMON_ERROR_STATUS: dict[str, int] = {
    # A field is wrong: see `err.errors`.
    "VALIDATION_FAILED": 400,
    "API_KEY_MISSING": 401,
    "API_KEY_WRONG_HEADER": 401,
    "API_KEY_MALFORMED": 401,
    "API_KEY_WRONG_TYPE": 401,
    "API_KEY_INVALID": 401,
    "API_KEY_WRONG_ENVIRONMENT": 401,
    "API_KEY_IP_NOT_ALLOWED": 401,
    "API_BILLING_UNPAID": 402,
    "API_KEY_INACTIVE": 403,
    "API_KEY_EXPIRED": 403,
    # Waysdrop suspended a store of this account: contact support. The same key works again
    # afterwards.
    "API_KEY_STORE_SUSPENDED": 403,
    "API_KEY_ORIGIN_NOT_ALLOWED": 403,
    # 401 on a route that takes no public key at all.
    "API_KEY_PUBLIC_NOT_ALLOWED": 403,
    "API_KEY_ROUTE_NOT_ALLOWED": 403,
    "SECRET_KEY_IN_BROWSER": 403,
    # JSON over 5 MB. Sending it again does not help.
    "PAYLOAD_TOO_LARGE": 413,
    # A character set or encoding the API doesn't take. Sending it again does not help.
    "UNSUPPORTED_MEDIA_TYPE": 415,
    "QUOTA_EXCEEDED": 429,
    "RATE_LIMITED": 429,
    # Maintenance, or read-only for calls that change something. Nothing was done: send it
    # again after `err.retry_after_seconds`, with the same idempotency key.
    "MAINTENANCE": 503,
    # The problem is on our side. Keep the idempotency key and the shopper token, and try again.
    "SERVICE_BUSY": 503,
}

# Codes only `create_delivery_request` returns.
DELIVERY_REQUEST_ERROR_STATUS: dict[str, int] = {
    "PAYMENT_METHOD_NOT_SUPPORTED": 422,
    "DELIVERY_TYPE_NOT_SUPPORTED": 422,
}


# Codes `resend_collection_link` returns. COLLECTION_LINK_NOT_NEEDED says why in `err.reason`
# (FINISHED, NO_LINK_USED or NO_CONTACT). The wait of COLLECTION_LINK_LIMIT is in
# `err.retry_after_seconds`.
COLLECTION_LINK_ERROR_STATUS: dict[str, int] = {
    "DELIVERY_NOT_FOUND": 404,
    "COLLECTION_NOT_READY": 409,
    "COLLECTION_LINK_NOT_NEEDED": 409,
    "COLLECTION_LINK_LIMIT": 429,
}


# Codes of `create_payment_checkout`.
PAYMENT_ERROR_STATUS: dict[str, int] = {
    # No payment page for this amount or country. Nothing was charged.
    "PAYMENT_UNAVAILABLE": 422,
    # Too much for one payment: `err.details["maximum"]["charge"]` is the most the payer can pay
    # now. `maximum` has `usd`, `credit` and `charge`, each `{"minor": text, "currency": ...}`.
    "TOP_UP_OVER_MAXIMUM": 422,
}

# Codes of `cancel_delivery_request`.
CANCEL_DELIVERY_ERROR_STATUS: dict[str, int] = {
    # The courier has collected it, or it has ended.
    "DELIVERY_NOT_CANCELLABLE": 409,
}

# `err.code` values of `client.webhooks`. The general ones come first. For a refused key or a limit
# `err.reason` says exactly what is wrong, with a code of COMMON_ERROR_STATUS such as
# `API_KEY_EXPIRED`.
WEBHOOK_ERROR_STATUS: dict[str, int] = {
    # An id is not a UUID, or the body can't be read.
    "BAD_REQUEST": 400,
    "INVALID_CURSOR": 400,
    # A field is wrong: see `err.errors`.
    "VALIDATION_FAILED": 400,
    # The key is missing, wrong or a public one: see `err.reason`.
    "UNAUTHENTICATED": 401,
    # Unpaid API usage: top up your merchant wallet.
    "HTTP_402": 402,
    # The key can't be used now: see `err.reason`.
    "FORBIDDEN": 403,
    "RATE_LIMITED": 429,
    "INTERNAL_ERROR": 500,
    "SERVICE_UNAVAILABLE": 503,
    "WEBHOOK_DELIVERY_NOT_FOUND": 404,
    "WEBHOOK_ENDPOINT_NOT_FOUND": 404,
    # It is being sent right now: look at it again in a moment.
    "WEBHOOK_DELIVERY_IN_FLIGHT": 409,
    # Switch the endpoint on first: `update_endpoint(id, {"status": "enabled"})`.
    "WEBHOOK_ENDPOINT_DISABLED": 409,
    # You have `err.details["max"]` endpoints: delete one first.
    "WEBHOOK_ENDPOINT_LIMIT": 409,
    # Only an endpoint that is `legacy` already can be sent `"format": "legacy"`.
    "WEBHOOK_FORMAT_LEGACY_ONLY": 409,
    # A `legacy` endpoint is always sent every event. Move it to `v2` to choose.
    "WEBHOOK_LEGACY_EVENTS_FIXED": 409,
    # `err.details["types"]` names the ones we don't know.
    "WEBHOOK_EVENT_TYPE_UNKNOWN": 422,
    # `from` must be before `to`, at most 7 days before it and 28 days ago.
    "WEBHOOK_REPLAY_RANGE_INVALID": 422,
    # We can't send to this address: `err.reason` says why, such as `NOT_HTTPS`.
    "WEBHOOK_URL_INVALID": 422,
    # 5 pings a minute per endpoint.
    "WEBHOOK_PING_RATE_LIMITED": 429,
}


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
    # We don't know this `currency`. Nothing was created or charged.
    "CURRENCY_UNAVAILABLE": 422,
    "PRICING_UNAVAILABLE": 422,
    "PACKAGE_TOO_HEAVY_FOR_TYPE": 422,
    "PACKAGE_TYPE_VEHICLE_NOT_ALLOWED": 422,
    "PACKAGE_TYPES_INCOMPATIBLE": 422,
    "NO_EQUIPPED_COURIERS": 422,
    "POD_UNAVAILABLE": 422,
    "PAYMENT_METHOD_UNAVAILABLE": 422,
    # No payment page for this amount or country. Nothing was created or charged.
    "PAYMENT_UNAVAILABLE": 422,
    "RECIPIENT_PHONE_REQUIRED": 422,
    "MAPS_UPSTREAM_UNAVAILABLE": 503,
}

# `details.code` values the Storefront routes (`client.storefront`, API 3.1.0) return, with
# their HTTP status. Codes shared with MULTI_STOP_ERROR_STATUS have the same status in both,
# except PRICING_UNAVAILABLE: 422 on deliveries, 503 here. A code with a second status says so.
# Always read the status from the answer (`err.status_code`). The codes any call can return are
# in COMMON_ERROR_STATUS. The API adds codes over time: match on these, and fall back on
# `status_code` for any other.
# Row results of a stock push or a product sync are not errors: read each row's `status`.
# STORE_NOT_TRADING (a store that is suspended, inactive or switched off) does not stop
# `catalogue.list_stores`, `shoppers.me`, `shoppers.sign_out`, `orders.get`, `orders.list`,
# `returns`, or reading price offers.
STOREFRONT_ERROR_STATUS: dict[str, int] = {
    "CONTACT_REQUIRED": 400,
    "IDEMPOTENCY_KEY_INVALID": 400,
    "IDEMPOTENCY_KEY_REQUIRED": 400,
    "INVALID_CURSOR": 400,
    # Choose another date or slot. 409 on an order whose slot ends before the store opens.
    "INVALID_DELIVERY_SLOT": 400,
    # The variant or the add-ons are not right for the product.
    "INVALID_OPTIONS": 400,
    "LOGIN_CODE_INVALID": 400,
    # Take the code (`details["promoCode"]`) out. 409 when it stopped working while the order was placed.
    "PROMO_INVALID": 400,
    "STOPS_INVALID_INPUT": 400,
    "SHOPPER_TOKEN_INVALID": 401,
    "INSUFFICIENT_FUNDS": 402,
    # The next four: Waysdrop refuses this account a sign-in on your site. Don't send another code.
    "ACCOUNT_BANNED": 403,
    # `details["restorableUntil"]` when the account can still be brought back.
    "ACCOUNT_CLOSED": 403,
    "ACCOUNT_UNAVAILABLE": 403,
    "IDENTITY_BLOCKED": 403,
    "PASSWORD_LOGIN_REQUIRED": 403,
    "PHONE_REQUIRED": 403,
    "STORE_NOT_TRADING": 403,
    "BRANCH_NOT_FOUND": 404,
    "ORDER_NOT_FOUND": 404,
    "PRICE_OFFER_NOT_FOUND": 404,
    "PRODUCT_NOT_FOUND": 404,
    "QUOTE_NOT_FOUND": 404,
    "STORE_NOT_FOUND": 404,
    # A flash deal in the bag has ended, is over the shopper's limit, or has sold out: quote again.
    "FLASH_ENDED": 409,
    "FLASH_LIMIT_REACHED": 409,
    "FLASH_SOLD_OUT": 409,
    "IDEMPOTENCY_KEY_REUSED": 409,
    "IDEMPOTENCY_REQUEST_IN_PROGRESS": 409,
    "IDEMPOTENCY_RESPONSE_UNAVAILABLE": 409,
    # `details["stores"]` names the short lines and what is left.
    "INSUFFICIENT_STOCK": 409,
    # The shopper owns or works for this store.
    "OWN_STORE_PURCHASE": 409,
    "PRICE_OFFER_CHANGED": 409,
    "PRICE_OFFER_IN_USE": 409,
    "PRICE_OFFER_UNAVAILABLE": 409,
    # An item or variant is not on sale, or has no price, now: quote again without it.
    "PRODUCT_UNAVAILABLE": 409,
    # Two of the codes can't be used together.
    "PROMO_CONFLICT": 409,
    "RETURN_FEE_DUE": 409,
    "RETURN_IN_APP": 409,
    "RETURN_NOT_ELIGIBLE": 409,
    "RETURN_TERMS_CHANGED": 409,
    # The seller takes no orders now: quote again.
    "STORE_UNAVAILABLE": 409,
    "TOTAL_CHANGED": 409,
    # A failed order retried after more than 2 hours: quote again and use a new idempotency key.
    "CHECKOUT_SESSION_EXPIRED": 410,
    "QUOTE_EXPIRED": 410,
    # The address was not found in an area we serve: check it, or use another one.
    "ADDRESS_NOT_FOUND": 422,
    # We don't serve the country of the address, or the shopper's own when there is none.
    # Trying again doesn't help.
    "ADDRESS_OUT_OF_SERVICE_AREA": 422,
    "ADDRESS_PIN_MISMATCH": 422,
    "ADDRESS_REQUIRED": 422,
    # The items are sold by more than 10 branches: split them into separate orders.
    "CHECKOUT_STORE_LIMIT": 422,
    "CURRENCY_UNAVAILABLE": 422,
    "DELIVERY_OPTIONS_INVALID": 422,
    # We can't deliver this bag to this address.
    "DELIVERY_UNAVAILABLE": 422,
    "ITEM_REQUIRED": 422,
    # Return quote: an item is too heavy to be sent back with us.
    "PACKAGE_TOO_HEAVY_FOR_TYPE": 422,
    "PAYMENT_UNAVAILABLE": 422,
    # Sign-in: we don't text numbers of this country. Let the shopper sign in with an email.
    "PHONE_COUNTRY_UNAVAILABLE": 422,
    "PICKUP_BRANCH_MISMATCH": 422,
    # This store's orders can't be collected: use DELIVERY.
    "PICKUP_UNAVAILABLE": 422,
    # 409 when it was switched off since the quote.
    "POD_UNAVAILABLE": 422,
    # 409 when the offer has ended or its reply time is over, 400 for a malformed amount, reason or note.
    "PRICE_OFFER_REFUSED": 422,
    "RETURN_URL_NOT_ALLOWED": 422,
    # Return quote: no road joins the shopper and the store.
    "ROUTE_UNREACHABLE": 422,
    # The address is farther than the store delivers.
    "STORE_OUT_OF_RANGE": 422,
    "LOGIN_RATE_LIMITED": 429,
    # `details["limit"]` says which limit. Always has a wait, except `TOO_MANY_LIVE`: an open
    # offer must be answered or withdrawn first.
    "PRICE_OFFER_LIMIT": 429,
    "PROMO_RATE_LIMITED": 429,
    "QUOTE_RATE_LIMITED": 429,
    # The address could not be looked up: try again.
    "MAPS_UPSTREAM_UNAVAILABLE": 503,
    "PAYMENT_START_FAILED": 503,
    # No price or exchange rate right now: try again in a moment. 422 on deliveries and return
    # quotes, where the route can't be priced.
    "PRICING_UNAVAILABLE": 503,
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


def _field_errors(value: object) -> list[WaysdropFieldError]:
    """`details.errors`, without anything that is not a field and a message. O(n)."""
    if not isinstance(value, list):
        return []
    found: list[WaysdropFieldError] = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        field, message = entry.get("field"), entry.get("message")
        if isinstance(field, str) and isinstance(message, str):
            found.append({"field": field, "message": message})
    return found


class WaysdropError(Exception):
    """A call the API (or something in front of it) refused. Branch on `code`, never on the
    message; for a code you don't know, go by `status_code`."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        details: Optional[dict[str, Any]] = None,
        quota: Optional[dict[str, Any]] = None,
        path: Optional[str] = None,
        retry_after_seconds: Optional[int] = None,
        correlation_id: Optional[str] = None,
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
        # What is wrong: each wrong field of a VALIDATION_FAILED. Empty on any other error, and
        # when no single field is to blame (a body that is not JSON): the message says what is.
        self.errors: list[WaysdropFieldError] = _field_errors((details or {}).get("errors"))
        # details.nextStep: what to do now, for you and your team. Don't show it to shoppers.
        self.next_step: Optional[str] = _str_or_none((details or {}).get("nextStep"))
        # The id of this call. Log it, and send it to Waysdrop support.
        self.correlation_id: Optional[str] = correlation_id
        # From the Retry-After header, when the API sent it (429, 503 SERVICE_BUSY and
        # MAINTENANCE, 409 IDEMPOTENCY_REQUEST_IN_PROGRESS).
        self.retry_after_seconds: Optional[int] = retry_after_seconds

    def __reduce__(self) -> Any:
        # `status_code` is keyword-only, so the default way of pickling an exception can't
        # rebuild one that crossed a queue or a process (Celery, multiprocessing).
        rebuild = partial(
            type(self),
            status_code=self.status_code,
            details=self.details,
            quota=self.quota,
            path=self.path,
            retry_after_seconds=self.retry_after_seconds,
            correlation_id=self.correlation_id,
        )
        return rebuild, self.args, self.__dict__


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
        correlation_id: Optional[str] = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            details=details,
            quota=quota,
            path=path,
            retry_after_seconds=retry_after_seconds,
            correlation_id=correlation_id,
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
    correlation_id: Optional[str] = None,
) -> WaysdropError:
    """The error for an API error body: a `RecipientPhoneRequiredError` for that code,
    else a `WaysdropError`. `retry_after` is the Retry-After header value, and
    `correlation_id` the X-Correlation-Id header, used when the body has none. O(n) in
    the number of field errors."""
    body: Mapping[str, Any] = data if isinstance(data, dict) else {}
    message = body.get("message", reason_phrase)
    if not isinstance(message, str):
        message = str(message)
    details = body.get("details")
    details = details if isinstance(details, dict) else None
    # `/v2/*` lists the wrong fields beside `details`, and keeps the quota inside it.
    errors = body.get("errors")
    if isinstance(errors, list) and (details or {}).get("errors") is None:
        details = {**(details or {}), "errors": errors}
    quota = body.get("quota")
    if quota is None:
        quota = (details or {}).get("quota")
    kwargs: dict[str, Any] = {
        "status_code": body.get("statusCode", status_code),
        "details": details,
        "quota": quota if isinstance(quota, dict) else None,
        "path": _str_or_none(body.get("path")),
        "retry_after_seconds": retry_after_header(retry_after),
        "correlation_id": _str_or_none(body.get("correlationId")) or correlation_id,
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
