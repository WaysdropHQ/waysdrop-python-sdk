"""The Storefront API (`client.storefront`, `/api/stores`, API 3.1.0): sell your own stores on
your own site. Secret key only.

Transport rules, for every call here:

- The client's `display_currency` is never added to the query or the body (these routes reject
  unknown query fields with 400): pass `currency` where a call has it.
- `shopper_token` is sent as the `X-Shopper-Token` header (never in the URL) and is never logged.
- `idempotency_key` (`^[A-Za-z0-9_.:-]{1,255}$`) goes in the `Idempotency-Key` header. A
  malformed key, and a missing or empty `shopper_token` where the route needs one, raise
  `ValueError` (or `TypeError` for a non-string) before any request is sent.
- A shopper token ends 30 minutes after its last use, at the latest 2 hours after sign-in. It
  never changes. It works only with the API key and the store it was made for.
- Errors are `WaysdropError` with the code in `.code` (see `STOREFRONT_ERROR_STATUS`, and
  `COMMON_ERROR_STATUS` for the codes any call can return). A store that is suspended, inactive
  or switched off is 403 `STORE_NOT_TRADING`, except on `catalogue.list_stores`, `shoppers.me`,
  `shoppers.sign_out`, `orders.get`, `orders.list`, `returns`, and reading price offers.
- Nothing is retried for you.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Awaitable, Callable, Mapping, Optional, Sequence, Union, cast

if sys.version_info >= (3, 10):
    from typing import TypeGuard
else:
    from typing_extensions import TypeGuard

from waysdrop._address import path_id
from waysdrop._secret import check_header_token
from waysdrop.storefront_types import (
    StorefrontAttribute,
    StorefrontBagQuote,
    StorefrontBranch,
    StorefrontBranchStock,
    StorefrontCreateOrderRequest,
    StorefrontLoginCodeRequest,
    StorefrontLoginCodeSent,
    StorefrontMakePriceOfferRequest,
    StorefrontOffer,
    StorefrontOrder,
    StorefrontOrderListItem,
    StorefrontOrderPlaced,
    StorefrontPage,
    StorefrontPriceOffer,
    StorefrontPriceOfferBounds,
    StorefrontPriceOfferDeclineReason,
    StorefrontProduct,
    StorefrontProductSyncRequest,
    StorefrontProductSyncResult,
    StorefrontQuoteRequest,
    StorefrontReturn,
    StorefrontReturnBookRequest,
    StorefrontReturnQuote,
    StorefrontReturnQuoteRequest,
    StorefrontShopper,
    StorefrontShopperSession,
    StorefrontSignedOut,
    StorefrontStockPushResult,
    StorefrontStockRow,
    StorefrontStore,
    StorefrontVerifyRequest,
    StorefrontWebhookEvent,
    StorefrontWebhookEventType,
)

SHOPPER_TOKEN_HEADER = "X-Shopper-Token"
IDEMPOTENCY_KEY_HEADER = "Idempotency-Key"


@dataclass(frozen=True)
class StorefrontCall:
    """One request, before it is sent: the same for the sync and the async client."""

    method: str
    path: str
    params: Optional[Mapping[str, Union[str, list[str]]]] = None
    body: Optional[Mapping[str, object]] = None
    # Not in the repr: it can hold the shopper's token.
    headers: Optional[Mapping[str, str]] = field(default=None, repr=False)


SendSync = Callable[[StorefrontCall], object]
SendAsync = Callable[[StorefrontCall], Awaitable[object]]


# ---------------------------------------------------------------- call builders (pure)


def _store_path(store_id: str, rest: str = "") -> str:
    return f"/api/stores/{path_id(store_id, 'store_id')}{rest}"


def _query(**entries: Union[str, int, list[str], None]) -> Optional[dict[str, Union[str, list[str]]]]:
    """The set query fields as strings (a list value repeats the key), or None when none are set."""
    out: dict[str, Union[str, list[str]]] = {}
    for key, value in entries.items():
        if value is None:
            continue
        out[key] = value if isinstance(value, list) else str(value)
    return out or None


def _iso_utc(value: Union[datetime, str]) -> str:
    """A datetime as ISO 8601 UTC with milliseconds and a `Z` (a naive datetime counts as UTC)."""
    if isinstance(value, str):
        return value
    moment = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def _shopper_headers(shopper_token: Optional[str], *, required: bool) -> dict[str, str]:
    if shopper_token is None and not required:
        return {}
    if not isinstance(shopper_token, str):
        raise TypeError("shopperToken is required: sign the shopper in first")
    if not shopper_token:
        raise ValueError("shopperToken is required: sign the shopper in first")
    return {SHOPPER_TOKEN_HEADER: check_header_token(shopper_token, "shopperToken")}


def _key_headers(idempotency_key: str) -> dict[str, str]:
    # Imported here: client.py imports this module.
    from waysdrop.client import _check_idempotency_key

    return {IDEMPOTENCY_KEY_HEADER: _check_idempotency_key(idempotency_key)}


def _headers(*parts: Mapping[str, str]) -> Optional[dict[str, str]]:
    merged: dict[str, str] = {}
    for part in parts:
        merged.update(part)
    return merged or None


def _list_stores(limit: Optional[int], cursor: Optional[str]) -> StorefrontCall:
    return StorefrontCall("GET", "/api/stores", params=_query(limit=limit, cursor=cursor))


def _get_store(store_id: str) -> StorefrontCall:
    return StorefrontCall("GET", _store_path(store_id))


def _list_branches(store_id: str, limit: Optional[int], cursor: Optional[str]) -> StorefrontCall:
    return StorefrontCall("GET", _store_path(store_id, "/branches"), params=_query(limit=limit, cursor=cursor))


def _list_products(
    store_id: str,
    limit: Optional[int],
    cursor: Optional[str],
    q: Optional[str],
    category: Optional[str],
    tags: Optional[Sequence[StorefrontAttribute]],
    ids: Optional[Sequence[str]],
    updated_since: Union[datetime, str, None],
    currency: Optional[str],
) -> StorefrontCall:
    params = _query(
        limit=limit,
        cursor=cursor,
        q=q,
        category=category,
        # One `tag=key=value` per filter, in order.
        tag=[f"{t['key']}={t['value']}" for t in tags] if tags else None,
        ids=",".join(ids) if ids else None,
        updatedSince=_iso_utc(updated_since) if updated_since is not None else None,
        currency=currency,
    )
    return StorefrontCall("GET", _store_path(store_id, "/products"), params=params)


def _get_product(store_id: str, id_or_slug: str, currency: Optional[str]) -> StorefrontCall:
    return StorefrontCall(
        "GET", _store_path(store_id, f"/products/{path_id(id_or_slug, 'id_or_slug')}"), params=_query(currency=currency)
    )


def _list_offers(store_id: str, limit: Optional[int], cursor: Optional[str], currency: Optional[str]) -> StorefrontCall:
    return StorefrontCall(
        "GET", _store_path(store_id, "/offers"), params=_query(limit=limit, cursor=cursor, currency=currency)
    )


def _sync_products(store_id: str, body: StorefrontProductSyncRequest, idempotency_key: str) -> StorefrontCall:
    headers = _headers(_key_headers(idempotency_key))
    return StorefrontCall(
        "POST", _store_path(store_id, "/products/sync"), body=cast(Mapping[str, object], body), headers=headers
    )


def _stock_path(store_id: str, branch_id: str) -> str:
    return _store_path(store_id, f"/branches/{path_id(branch_id, 'branch_id')}/stock")


def _list_stock(store_id: str, branch_id: str, limit: Optional[int], cursor: Optional[str]) -> StorefrontCall:
    return StorefrontCall("GET", _stock_path(store_id, branch_id), params=_query(limit=limit, cursor=cursor))


def _set_stock(
    store_id: str, branch_id: str, rows: Sequence[StorefrontStockRow], idempotency_key: str
) -> StorefrontCall:
    headers = _headers(_key_headers(idempotency_key))
    return StorefrontCall("PUT", _stock_path(store_id, branch_id), body={"items": list(rows)}, headers=headers)


def _send_code(store_id: str, body: StorefrontLoginCodeRequest) -> StorefrontCall:
    return StorefrontCall("POST", _store_path(store_id, "/shoppers/login-code"), body=cast(Mapping[str, object], body))


def _verify(store_id: str, body: StorefrontVerifyRequest) -> StorefrontCall:
    return StorefrontCall("POST", _store_path(store_id, "/shoppers/verify"), body=cast(Mapping[str, object], body))


def _me(store_id: str, shopper_token: str, limit: Optional[int], cursor: Optional[str]) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall(
        "GET", _store_path(store_id, "/shoppers/me"), params=_query(limit=limit, cursor=cursor), headers=headers
    )


def _sign_out(store_id: str, shopper_token: str) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall("POST", _store_path(store_id, "/shoppers/sign-out"), headers=headers)


def _list_orders(
    store_id: str, updated_since: Union[datetime, str, None], limit: Optional[int], cursor: Optional[str]
) -> StorefrontCall:
    since = _iso_utc(updated_since) if updated_since is not None else None
    params = _query(updatedSince=since, limit=limit, cursor=cursor)
    return StorefrontCall("GET", _store_path(store_id, "/orders"), params=params)


def _quote(store_id: str, body: StorefrontQuoteRequest, shopper_token: Optional[str]) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=False))
    return StorefrontCall("POST", _store_path(store_id, "/quote"), body=cast(Mapping[str, object], body), headers=headers)


def _create_order(
    store_id: str, body: StorefrontCreateOrderRequest, shopper_token: str, idempotency_key: str
) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True), _key_headers(idempotency_key))
    return StorefrontCall("POST", _store_path(store_id, "/orders"), body=cast(Mapping[str, object], body), headers=headers)


def _get_order(store_id: str, order_id: str, shopper_token: Optional[str]) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=False))
    return StorefrontCall("GET", _store_path(store_id, f"/orders/{path_id(order_id, 'order_id')}"), headers=headers)


def _return_path(store_id: str, order_id: str, rest: str = "") -> str:
    return _store_path(store_id, f"/orders/{path_id(order_id, 'order_id')}/return{rest}")


def _get_return(store_id: str, order_id: str, shopper_token: str) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall("GET", _return_path(store_id, order_id), headers=headers)


def _quote_return(
    store_id: str, order_id: str, body: StorefrontReturnQuoteRequest, shopper_token: str
) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall(
        "POST", _return_path(store_id, order_id, "/quote"), body=cast(Mapping[str, object], body), headers=headers
    )


def _book_return(
    store_id: str, order_id: str, body: StorefrontReturnBookRequest, shopper_token: str, idempotency_key: str
) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True), _key_headers(idempotency_key))
    return StorefrontCall(
        "POST", _return_path(store_id, order_id), body=cast(Mapping[str, object], body), headers=headers
    )


def _offer_path(store_id: str, rest: str = "") -> str:
    return _store_path(store_id, f"/price-offers{rest}")


def _offer_bounds(
    store_id: str, variant_id: Optional[str], product_id: Optional[str], quantity: int, shopper_token: str
) -> StorefrontCall:
    params = _query(variantId=variant_id, productId=product_id, quantity=quantity)
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall("GET", _offer_path(store_id, "/bounds"), params=params, headers=headers)


def _list_price_offers(
    store_id: str, shopper_token: str, limit: Optional[int], cursor: Optional[str]
) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall("GET", _offer_path(store_id), params=_query(limit=limit, cursor=cursor), headers=headers)


def _get_price_offer(store_id: str, offer_id: str, shopper_token: str) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True))
    return StorefrontCall("GET", _offer_path(store_id, f"/{path_id(offer_id, 'offer_id')}"), headers=headers)


def _write_offer(
    path: str, body: Optional[Mapping[str, object]], shopper_token: str, idempotency_key: str
) -> StorefrontCall:
    headers = _headers(_shopper_headers(shopper_token, required=True), _key_headers(idempotency_key))
    return StorefrontCall("POST", path, body=body, headers=headers)


def _make_offer(
    store_id: str, body: StorefrontMakePriceOfferRequest, shopper_token: str, idempotency_key: str
) -> StorefrontCall:
    return _write_offer(_offer_path(store_id), cast(Mapping[str, object], body), shopper_token, idempotency_key)


def _answer_offer(
    store_id: str,
    offer_id: str,
    action: str,
    body: Optional[Mapping[str, object]],
    shopper_token: str,
    idempotency_key: str,
) -> StorefrontCall:
    path = _offer_path(store_id, f"/{path_id(offer_id, 'offer_id')}/{action}")
    return _write_offer(path, body, shopper_token, idempotency_key)


def _decline_offer(
    store_id: str,
    offer_id: str,
    reason: Optional[StorefrontPriceOfferDeclineReason],
    note: Optional[str],
    shopper_token: str,
    idempotency_key: str,
) -> StorefrontCall:
    body = {k: v for k, v in (("reason", reason), ("note", note)) if v is not None}
    return _answer_offer(store_id, offer_id, "decline", body, shopper_token, idempotency_key)


# ---------------------------------------------------------------- sync groups


class StorefrontCatalogue:
    """Stores, branches, products, offers, and product sync."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def list_stores(
        self, *, limit: Optional[int] = None, cursor: Optional[str] = None
    ) -> StorefrontPage[StorefrontStore]:
        """`GET /api/stores`: your account's stores. Stays open for a store that cannot trade."""
        return cast("StorefrontPage[StorefrontStore]", self._send(_list_stores(limit, cursor)))

    def get_store(self, store_id: str) -> StorefrontStore:
        """`GET /api/stores/{storeId}`."""
        return cast(StorefrontStore, self._send(_get_store(store_id)))

    def list_branches(
        self, store_id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None
    ) -> StorefrontPage[StorefrontBranch]:
        """`GET .../branches`."""
        return cast("StorefrontPage[StorefrontBranch]", self._send(_list_branches(store_id, limit, cursor)))

    def list_products(
        self,
        store_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        q: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[Sequence[StorefrontAttribute]] = None,
        ids: Optional[Sequence[str]] = None,
        updated_since: Union[datetime, str, None] = None,
        currency: Optional[str] = None,
    ) -> StorefrontPage[StorefrontProduct]:
        """`GET .../products`. `tags` repeat as `tag=key=value`, `ids` are comma-joined,
        `updated_since` is sent as ISO 8601 UTC with a `Z`."""
        call = _list_products(store_id, limit, cursor, q, category, tags, ids, updated_since, currency)
        return cast("StorefrontPage[StorefrontProduct]", self._send(call))

    def get_product(self, store_id: str, id_or_slug: str, *, currency: Optional[str] = None) -> StorefrontProduct:
        """`GET .../products/{idOrSlug}`."""
        return cast(StorefrontProduct, self._send(_get_product(store_id, id_or_slug, currency)))

    def list_offers(
        self,
        store_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        currency: Optional[str] = None,
    ) -> StorefrontPage[StorefrontOffer]:
        """`GET .../offers`: offers checkout applies by itself and the store pays for (never
        Waysdrop-funded ones), audiences EVERYONE and PAST_BUYERS only; a page can be short."""
        return cast("StorefrontPage[StorefrontOffer]", self._send(_list_offers(store_id, limit, cursor, currency)))

    def sync_products(
        self, store_id: str, body: StorefrontProductSyncRequest, *, idempotency_key: str
    ) -> StorefrontProductSyncResult:
        """`POST .../products/sync` (`idempotency_key` required). 200 even when rows fail: read each row."""
        return cast(StorefrontProductSyncResult, self._send(_sync_products(store_id, body, idempotency_key)))


class StorefrontStock:
    """A branch's stock, read and set row by row."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def list(
        self,
        store_id: str,
        branch_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontBranchStock]:
        """`GET .../branches/{branchId}/stock` (the store's own id is the main store's branch).

        To sell from the branch, quote and order with the row's `branchVariantId`, or its
        `branchProductId` when that is None. The store's own ids sell from the main store."""
        return cast(
            "StorefrontPage[StorefrontBranchStock]", self._send(_list_stock(store_id, branch_id, limit, cursor))
        )

    def set(
        self,
        store_id: str,
        branch_id: str,
        rows: Sequence[StorefrontStockRow],
        *,
        idempotency_key: str,
    ) -> StorefrontStockPushResult:
        """`PUT .../branches/{branchId}/stock` with `{"items": rows}` (`idempotency_key` required,
        at most 500 rows). 200 even when rows fail: read each row's `status`."""
        return cast(StorefrontStockPushResult, self._send(_set_stock(store_id, branch_id, rows, idempotency_key)))


class StorefrontShoppers:
    """Sign a shopper in with a one-time code, and out again."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def send_code(self, store_id: str, body: StorefrontLoginCodeRequest) -> StorefrontLoginCodeSent:
        """`POST .../shoppers/login-code`: exactly one of `phone` and `email`.
        On staging the code is always `000000`."""
        return cast(StorefrontLoginCodeSent, self._send(_send_code(store_id, body)))

    def verify(self, store_id: str, body: StorefrontVerifyRequest) -> StorefrontShopperSession:
        """`POST .../shoppers/verify`: returns the shopper token. It ends 30 minutes after its
        last use, at the latest 2 hours after sign-in (`sessionEndsAt`), and it never changes."""
        return cast(StorefrontShopperSession, self._send(_verify(store_id, body)))

    def me(
        self,
        store_id: str,
        *,
        shopper_token: str,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontShopper:
        """`GET .../shoppers/me`: the shopper and their orders (`shopper_token` required)."""
        return cast(StorefrontShopper, self._send(_me(store_id, shopper_token, limit, cursor)))

    def sign_out(self, store_id: str, *, shopper_token: str) -> StorefrontSignedOut:
        """`POST .../shoppers/sign-out`: end this shopper token at once. The shopper's other
        sign-ins stay.

        `SHOPPER_TOKEN_INVALID` means it had ended already: treat it as signed out. After any
        other failure the token may still work: send the sign-out again."""
        return cast(StorefrontSignedOut, self._send(_sign_out(store_id, shopper_token)))


class StorefrontOrders:
    """Quote a bag, place an order, read and list orders."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def quote(
        self, store_id: str, body: StorefrontQuoteRequest, *, shopper_token: Optional[str] = None
    ) -> StorefrontBagQuote:
        """`POST .../quote`. With a `shopper_token`, offers the shopper qualifies for are included."""
        return cast(StorefrontBagQuote, self._send(_quote(store_id, body, shopper_token)))

    def create(
        self,
        store_id: str,
        body: StorefrontCreateOrderRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontOrderPlaced:
        """`POST .../orders` (`shopper_token` and `idempotency_key` required). A total that
        changed since the quote is 409 `TOTAL_CHANGED` (`details["total"]` is the new one).

        The shopper comes back to your `returnUrl` with `?ref=<paymentReference>`. Coming back
        is not proof of payment: read the order."""
        return cast(StorefrontOrderPlaced, self._send(_create_order(store_id, body, shopper_token, idempotency_key)))

    def get(self, store_id: str, order_id: str, *, shopper_token: Optional[str] = None) -> StorefrontOrder:
        """`GET .../orders/{orderId}`."""
        return cast(StorefrontOrder, self._send(_get_order(store_id, order_id, shopper_token)))

    def list(
        self,
        store_id: str,
        *,
        updated_since: Union[datetime, str, None] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontOrderListItem]:
        """`GET .../orders`: the orders of this store and its branches placed with any of your
        account's API keys, newest first. No shopper token, and nothing about the shopper.

        To catch up after your server was down, send `updated_since` (a minute before your last
        good read), keep it the same on every page and read every page. An order can come
        twice. A `datetime` is sent as ISO 8601 UTC (a naive one counts as UTC); text is sent
        as you give it."""
        call = _list_orders(store_id, updated_since, limit, cursor)
        return cast("StorefrontPage[StorefrontOrderListItem]", self._send(call))


class StorefrontReturns:
    """An order's return: status, quote, booking."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def get(self, store_id: str, order_id: str, *, shopper_token: str) -> StorefrontReturn:
        """`GET .../orders/{orderId}/return` (`shopper_token` required)."""
        return cast(StorefrontReturn, self._send(_get_return(store_id, order_id, shopper_token)))

    def quote(
        self, store_id: str, order_id: str, body: StorefrontReturnQuoteRequest, *, shopper_token: str
    ) -> StorefrontReturnQuote:
        """`POST .../orders/{orderId}/return/quote` (`shopper_token` required)."""
        return cast(StorefrontReturnQuote, self._send(_quote_return(store_id, order_id, body, shopper_token)))

    def book(
        self,
        store_id: str,
        order_id: str,
        body: StorefrontReturnBookRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontReturn:
        """`POST .../orders/{orderId}/return` (`shopper_token` and `idempotency_key` required)."""
        return cast(
            StorefrontReturn, self._send(_book_return(store_id, order_id, body, shopper_token, idempotency_key))
        )


class StorefrontPriceOffers:
    """Prices a shopper offers your store ("offers" elsewhere are promotions).

    Your store answers in Waysdrop, not here. Every call needs `shopper_token`; those that change
    something also need `idempotency_key` and a phone sign-in.
    """

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def bounds(
        self,
        store_id: str,
        *,
        quantity: int,
        shopper_token: str,
        variant_id: Optional[str] = None,
        product_id: Optional[str] = None,
    ) -> StorefrontPriceOfferBounds:
        """`GET .../price-offers/bounds`: what may be offered. Pass `variant_id`, or `product_id` without variants."""
        return cast(StorefrontPriceOfferBounds, self._send(_offer_bounds(store_id, variant_id, product_id, quantity, shopper_token)))

    def make(
        self,
        store_id: str,
        body: StorefrontMakePriceOfferRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontPriceOffer:
        """`POST .../price-offers`: offer the store a price for one. It can come back already answered."""
        return cast(StorefrontPriceOffer, self._send(_make_offer(store_id, body, shopper_token, idempotency_key)))

    def list(
        self,
        store_id: str,
        *,
        shopper_token: str,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontPriceOffer]:
        """`GET .../price-offers`: the shopper's offers at this store, newest first."""
        return cast("StorefrontPage[StorefrontPriceOffer]", self._send(_list_price_offers(store_id, shopper_token, limit, cursor)))

    def get(self, store_id: str, offer_id: str, *, shopper_token: str) -> StorefrontPriceOffer:
        """`GET .../price-offers/{offerId}`."""
        return cast(StorefrontPriceOffer, self._send(_get_price_offer(store_id, offer_id, shopper_token)))

    def accept(
        self, store_id: str, offer_id: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        """Agree to the store's price."""
        return cast(StorefrontPriceOffer, self._send(_answer_offer(store_id, offer_id, "accept", None, shopper_token, idempotency_key)))

    def counter(
        self, store_id: str, offer_id: str, unit_price_minor: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        """Answer the store with another price, within `counterRange`."""
        return cast(StorefrontPriceOffer, self._send(_answer_offer(store_id, offer_id, "counter", {"unitPriceMinor": unit_price_minor}, shopper_token, idempotency_key)))

    def decline(
        self,
        store_id: str,
        offer_id: str,
        *,
        shopper_token: str,
        idempotency_key: str,
        reason: Optional[StorefrontPriceOfferDeclineReason] = None,
        note: Optional[str] = None,
    ) -> StorefrontPriceOffer:
        """End the offer. A `note` (at most 200 characters) needs a `reason`."""
        return cast(StorefrontPriceOffer, self._send(_decline_offer(store_id, offer_id, reason, note, shopper_token, idempotency_key)))

    def withdraw(
        self, store_id: str, offer_id: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        """Take the offer back, or give up an agreed price no order holds."""
        return cast(StorefrontPriceOffer, self._send(_answer_offer(store_id, offer_id, "withdraw", None, shopper_token, idempotency_key)))


class StorefrontApi:
    """`WaysdropClient.storefront`."""

    def __init__(self, send: SendSync) -> None:
        self.catalogue = StorefrontCatalogue(send)
        self.stock = StorefrontStock(send)
        self.shoppers = StorefrontShoppers(send)
        self.orders = StorefrontOrders(send)
        self.returns = StorefrontReturns(send)
        self.price_offers = StorefrontPriceOffers(send)


# ---------------------------------------------------------------- async groups (same calls, awaited)


class AsyncStorefrontCatalogue:
    """Async `StorefrontCatalogue`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def list_stores(
        self, *, limit: Optional[int] = None, cursor: Optional[str] = None
    ) -> StorefrontPage[StorefrontStore]:
        return cast("StorefrontPage[StorefrontStore]", await self._send(_list_stores(limit, cursor)))

    async def get_store(self, store_id: str) -> StorefrontStore:
        return cast(StorefrontStore, await self._send(_get_store(store_id)))

    async def list_branches(
        self, store_id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None
    ) -> StorefrontPage[StorefrontBranch]:
        return cast("StorefrontPage[StorefrontBranch]", await self._send(_list_branches(store_id, limit, cursor)))

    async def list_products(
        self,
        store_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        q: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[Sequence[StorefrontAttribute]] = None,
        ids: Optional[Sequence[str]] = None,
        updated_since: Union[datetime, str, None] = None,
        currency: Optional[str] = None,
    ) -> StorefrontPage[StorefrontProduct]:
        call = _list_products(store_id, limit, cursor, q, category, tags, ids, updated_since, currency)
        return cast("StorefrontPage[StorefrontProduct]", await self._send(call))

    async def get_product(
        self, store_id: str, id_or_slug: str, *, currency: Optional[str] = None
    ) -> StorefrontProduct:
        return cast(StorefrontProduct, await self._send(_get_product(store_id, id_or_slug, currency)))

    async def list_offers(
        self,
        store_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        currency: Optional[str] = None,
    ) -> StorefrontPage[StorefrontOffer]:
        return cast("StorefrontPage[StorefrontOffer]", await self._send(_list_offers(store_id, limit, cursor, currency)))

    async def sync_products(
        self, store_id: str, body: StorefrontProductSyncRequest, *, idempotency_key: str
    ) -> StorefrontProductSyncResult:
        return cast(StorefrontProductSyncResult, await self._send(_sync_products(store_id, body, idempotency_key)))


class AsyncStorefrontStock:
    """Async `StorefrontStock`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def list(
        self,
        store_id: str,
        branch_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontBranchStock]:
        return cast(
            "StorefrontPage[StorefrontBranchStock]", await self._send(_list_stock(store_id, branch_id, limit, cursor))
        )

    async def set(
        self,
        store_id: str,
        branch_id: str,
        rows: Sequence[StorefrontStockRow],
        *,
        idempotency_key: str,
    ) -> StorefrontStockPushResult:
        return cast(
            StorefrontStockPushResult, await self._send(_set_stock(store_id, branch_id, rows, idempotency_key))
        )


class AsyncStorefrontShoppers:
    """Async `StorefrontShoppers`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def send_code(self, store_id: str, body: StorefrontLoginCodeRequest) -> StorefrontLoginCodeSent:
        return cast(StorefrontLoginCodeSent, await self._send(_send_code(store_id, body)))

    async def verify(self, store_id: str, body: StorefrontVerifyRequest) -> StorefrontShopperSession:
        return cast(StorefrontShopperSession, await self._send(_verify(store_id, body)))

    async def me(
        self,
        store_id: str,
        *,
        shopper_token: str,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontShopper:
        return cast(StorefrontShopper, await self._send(_me(store_id, shopper_token, limit, cursor)))

    async def sign_out(self, store_id: str, *, shopper_token: str) -> StorefrontSignedOut:
        """Async `StorefrontShoppers.sign_out`."""
        return cast(StorefrontSignedOut, await self._send(_sign_out(store_id, shopper_token)))


class AsyncStorefrontOrders:
    """Async `StorefrontOrders`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def quote(
        self, store_id: str, body: StorefrontQuoteRequest, *, shopper_token: Optional[str] = None
    ) -> StorefrontBagQuote:
        return cast(StorefrontBagQuote, await self._send(_quote(store_id, body, shopper_token)))

    async def create(
        self,
        store_id: str,
        body: StorefrontCreateOrderRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontOrderPlaced:
        return cast(
            StorefrontOrderPlaced, await self._send(_create_order(store_id, body, shopper_token, idempotency_key))
        )

    async def get(self, store_id: str, order_id: str, *, shopper_token: Optional[str] = None) -> StorefrontOrder:
        return cast(StorefrontOrder, await self._send(_get_order(store_id, order_id, shopper_token)))

    async def list(
        self,
        store_id: str,
        *,
        updated_since: Union[datetime, str, None] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontOrderListItem]:
        """Async `StorefrontOrders.list`."""
        call = _list_orders(store_id, updated_since, limit, cursor)
        return cast("StorefrontPage[StorefrontOrderListItem]", await self._send(call))


class AsyncStorefrontReturns:
    """Async `StorefrontReturns`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def get(self, store_id: str, order_id: str, *, shopper_token: str) -> StorefrontReturn:
        return cast(StorefrontReturn, await self._send(_get_return(store_id, order_id, shopper_token)))

    async def quote(
        self, store_id: str, order_id: str, body: StorefrontReturnQuoteRequest, *, shopper_token: str
    ) -> StorefrontReturnQuote:
        return cast(StorefrontReturnQuote, await self._send(_quote_return(store_id, order_id, body, shopper_token)))

    async def book(
        self,
        store_id: str,
        order_id: str,
        body: StorefrontReturnBookRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontReturn:
        return cast(
            StorefrontReturn,
            await self._send(_book_return(store_id, order_id, body, shopper_token, idempotency_key)),
        )


class AsyncStorefrontPriceOffers:
    """Async `StorefrontPriceOffers`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def bounds(
        self,
        store_id: str,
        *,
        quantity: int,
        shopper_token: str,
        variant_id: Optional[str] = None,
        product_id: Optional[str] = None,
    ) -> StorefrontPriceOfferBounds:
        return cast(StorefrontPriceOfferBounds, await self._send(_offer_bounds(store_id, variant_id, product_id, quantity, shopper_token)))

    async def make(
        self,
        store_id: str,
        body: StorefrontMakePriceOfferRequest,
        *,
        shopper_token: str,
        idempotency_key: str,
    ) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_make_offer(store_id, body, shopper_token, idempotency_key)))

    async def list(
        self,
        store_id: str,
        *,
        shopper_token: str,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> StorefrontPage[StorefrontPriceOffer]:
        return cast("StorefrontPage[StorefrontPriceOffer]", await self._send(_list_price_offers(store_id, shopper_token, limit, cursor)))

    async def get(self, store_id: str, offer_id: str, *, shopper_token: str) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_get_price_offer(store_id, offer_id, shopper_token)))

    async def accept(
        self, store_id: str, offer_id: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_answer_offer(store_id, offer_id, "accept", None, shopper_token, idempotency_key)))

    async def counter(
        self, store_id: str, offer_id: str, unit_price_minor: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_answer_offer(store_id, offer_id, "counter", {"unitPriceMinor": unit_price_minor}, shopper_token, idempotency_key)))

    async def decline(
        self,
        store_id: str,
        offer_id: str,
        *,
        shopper_token: str,
        idempotency_key: str,
        reason: Optional[StorefrontPriceOfferDeclineReason] = None,
        note: Optional[str] = None,
    ) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_decline_offer(store_id, offer_id, reason, note, shopper_token, idempotency_key)))

    async def withdraw(
        self, store_id: str, offer_id: str, *, shopper_token: str, idempotency_key: str
    ) -> StorefrontPriceOffer:
        return cast(StorefrontPriceOffer, await self._send(_answer_offer(store_id, offer_id, "withdraw", None, shopper_token, idempotency_key)))


class AsyncStorefrontApi:
    """`AsyncWaysdropClient.storefront`."""

    def __init__(self, send: SendAsync) -> None:
        self.catalogue = AsyncStorefrontCatalogue(send)
        self.stock = AsyncStorefrontStock(send)
        self.shoppers = AsyncStorefrontShoppers(send)
        self.orders = AsyncStorefrontOrders(send)
        self.returns = AsyncStorefrontReturns(send)
        self.price_offers = AsyncStorefrontPriceOffers(send)


# ---------------------------------------------------------------- webhooks (v2)

STOREFRONT_WEBHOOK_EVENT_TYPES: tuple[StorefrontWebhookEventType, ...] = (
    "product.updated",
    "product.deleted",
    "inventory.updated",
    "offer.updated",
    "store.updated",
    "price_offer.updated",
)

_STOREFRONT_EVENT_TYPE_SET: frozenset[str] = frozenset(STOREFRONT_WEBHOOK_EVENT_TYPES)


def is_storefront_webhook_event(
    event: object, event_type: Optional[StorefrontWebhookEventType] = None
) -> TypeGuard[StorefrontWebhookEvent]:
    """True when `event` is a dict whose `type` is a Storefront event type (and is `event_type`,
    when given). A type check only (O(1)): it never looks at `data`.

    It does not verify the signature: check it on the raw body first, then `json.loads`.
    """
    if not isinstance(event, dict):
        return False
    kind = event.get("type")
    return isinstance(kind, str) and kind in _STOREFRONT_EVENT_TYPE_SET and (event_type is None or kind == event_type)
