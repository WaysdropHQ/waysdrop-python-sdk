from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence, Union, cast

import httpx

from waysdrop.types import (
    CreatePackageBody,
    EditPackageBody,
    FleetType,
    CityLocation,
    StateLocation,
    AccountSummary,
    DeliveryDetail,
    MerchantWallet,
    CountryLocation,
    DeliveryPackage,
    PricingResponse,
    WebhookEnvelope,
    RouteDataResponse,
    ExchangeRateResponse,
    CancelDeliveryResponse,
    CreateDeliveryResponse,
    ResendCollectionLinkResponse,
    ListDeliveriesResponse,
    ConvertCurrencyResponse,
    PaymentCheckoutResponse,
    PaymentByExternalReferenceResponse,
    MultiStopQuote,
    DeliveryStopsRequest,
    MultiStopDeliveryResult,
    CreateMultiStopDelivery,
    UploadImagesResponse,
)
from waysdrop._address import check_address, path_id
from waysdrop._answer import read_answer, time_limit
from waysdrop._images import ImageFile, images_form
from waysdrop._secret import Secret
from waysdrop.errors import WaysdropError, infer_base_url, retry_after_header, validate_api_key, waysdrop_error_from
from waysdrop.storefront import AsyncStorefrontApi, StorefrontApi, StorefrontCall
from waysdrop.webhook_endpoints import AsyncWebhooksApi, WebhooksApi

_IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9_.:-]{1,255}")


def _check_idempotency_key(key: object) -> str:
    """The key, or a TypeError / ValueError before any request is sent."""
    if not isinstance(key, str):
        raise TypeError("idempotency_key must be a string")
    if not _IDEMPOTENCY_KEY.fullmatch(key):
        raise ValueError("idempotency_key must match ^[A-Za-z0-9_.:-]{1,255}$")
    return key


# ---------------------------------------------------------------- the requests (pure)
#
# Each call is built once, here, and sent by the sync or the async client: the two can't differ.


@dataclass(frozen=True)
class _Call:
    """One request before it is sent."""

    method: str
    path: str
    params: Optional[Mapping[str, object]] = None
    body: Optional[Mapping[str, object]] = None
    # Not in the repr, as on `StorefrontCall`.
    headers: Optional[Mapping[str, str]] = field(default=None, repr=False)
    # A body that is not JSON, sent instead of `body`. Its Content-Type goes in `headers`.
    content: Optional[bytes] = field(default=None, repr=False)


def _get(path: str, display_currency: Optional[str], /, **params: object) -> _Call:
    """A read: the params that are set, and the client's display currency unless one is given."""
    query = {key: value for key, value in params.items() if value is not None}
    if display_currency and "currency" not in query:
        query["currency"] = display_currency
    return _Call("GET", path, params=query)


def _post(
    path: str,
    body: Mapping[str, object],
    display_currency: Optional[str],
    currency: Optional[str] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> _Call:
    """A write, with `currency` (else the client's display currency) in the query."""
    chosen = currency or display_currency
    return _Call("POST", path, params={"currency": chosen} if chosen else None, body=body, headers=headers)


def _with_currency(
    body: Mapping[str, object], display_currency: Optional[str], currency: Optional[str]
) -> Mapping[str, object]:
    """`body` with the currency in it too, unless it names one."""
    chosen = currency or display_currency
    if chosen and "currency" not in body:
        return {**body, "currency": chosen}
    return body


def _create_delivery_request(
    body: dict, display_currency: Optional[str], currency: Optional[str], idempotency_key: Optional[str]
) -> _Call:
    headers = None if idempotency_key is None else {"Idempotency-Key": _check_idempotency_key(idempotency_key)}
    with_currency = _with_currency(body, display_currency, currency)
    return _post("/api/request", with_currency, display_currency, currency, headers)


def _cancel_delivery_request(delivery_id: str, display_currency: Optional[str]) -> _Call:
    return _post(f"/api/request/{path_id(delivery_id, 'delivery_id')}/cancel", {}, display_currency)


def _resend_collection_link(delivery_id: str) -> _Call:
    # No body and no currency: the answer has no money.
    return _Call("POST", f"/api/deliveries/{path_id(delivery_id, 'delivery_id')}/collection-link")


def _priced_post(
    path: str, body: Mapping[str, object], display_currency: Optional[str], currency: Optional[str]
) -> _Call:
    """A write whose body carries the currency as well as the query."""
    return _post(path, _with_currency(body, display_currency, currency), display_currency, currency)


def _delete_package(package_id: str) -> _Call:
    return _Call("DELETE", f"/api/package/{path_id(package_id, 'package_id')}")


def _exchange_rate(from_currency: str, to_currency: str, display_currency: Optional[str]) -> _Call:
    # `from` is a Python keyword, so the two names go in as a dict.
    pair: dict[str, object] = {"from": from_currency, "to": to_currency}
    return _get("/api/exchange-rate", display_currency, **pair)


def _convert_currency(amount: float, from_currency: str, to_currency: str, display_currency: Optional[str]) -> _Call:
    pair: dict[str, object] = {"from": from_currency, "to": to_currency}
    return _get("/api/convert", display_currency, amount=amount, **pair)


def _list_deliveries(
    display_currency: Optional[str],
    status: Optional[str],
    search: Optional[str],
    page: Optional[int],
    limit: Optional[int],
    currency: Optional[str],
    external_reference: Optional[str],
) -> _Call:
    return _get(
        "/api/deliveries",
        display_currency,
        status=status,
        search=search,
        page=page,
        limit=limit,
        currency=currency,
        externalReference=external_reference,
    )


def _get_delivery(delivery_id: str, display_currency: Optional[str], currency: Optional[str]) -> _Call:
    path = f"/api/deliveries/{path_id(delivery_id, 'delivery_id')}"
    return _get(path, display_currency, currency=currency)


def _quote_multi_stop(body: DeliveryStopsRequest) -> _Call:
    return _Call("POST", "/api/deliveries/quote", body=cast(Mapping[str, object], body))


def _create_multi_stop(
    body: CreateMultiStopDelivery, idempotency_key: str, display_currency: Optional[str], currency: Optional[str]
) -> _Call:
    headers = {"Idempotency-Key": _check_idempotency_key(idempotency_key)}
    return _post("/api/deliveries", cast(Mapping[str, object], body), display_currency, currency, headers)


def _payment_by_reference(external_reference: str, display_currency: Optional[str]) -> _Call:
    encoded = path_id(external_reference, "external_reference")
    return _get(f"/api/payments/by-external-reference/{encoded}", display_currency)


def _upload_images(files: Sequence[ImageFile]) -> _Call:
    # No display currency and no idempotency key.
    content, content_type = images_form(files)
    return _Call(
        "POST",
        "/file/bulk-upload",
        params={"use": "delivery"},
        content=content,
        headers={"Content-Type": content_type},
    )


# ---------------------------------------------------------------- the clients


class _ClientBase:
    """What both clients are made of: the checked options, and how a request goes out."""

    def __init__(
        self,
        api_key: str,
        base_url: str | None,
        timeout: float,
        display_currency: str | None,
        correlation_id: str | None,
    ) -> None:
        validate_api_key(api_key)
        # Wrapped, so printing or dumping the client never shows the key.
        self._api_key = Secret(api_key)
        self._base_url = check_address(base_url or infer_base_url(api_key), "base_url")
        self._timeout = timeout
        self._display_currency = display_currency
        self._correlation_id = correlation_id

    def _http_args(
        self, call: Union[_Call, StorefrontCall], client: httpx.Client | httpx.AsyncClient
    ) -> dict[str, Any]:
        """The arguments of `client.request`."""
        # Caller headers first, so they can never override auth.
        headers = {**(call.headers or {}), "api-key": self._api_key.reveal(), "Accept": "application/json"}
        if self._correlation_id:
            headers["X-Correlation-Id"] = self._correlation_id
        return {
            "method": call.method,
            "url": f"{self._base_url}{call.path}",
            "headers": headers,
            "params": call.params or None,
            "content": call.content if isinstance(call, _Call) else None,
            "json": call.body,
            # Followed, a redirect would carry the key to another address.
            "follow_redirects": False,
            "timeout": time_limit(client, self._timeout),
        }


class WaysdropClient(_ClientBase):
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
        display_currency: str | None = None,
        correlation_id: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, display_currency, correlation_id)
        self._client = client or httpx.Client(timeout=timeout)
        # The Storefront API (/api/stores): sell your own stores on your own site. Secret key only.
        # Its routes never take the client's display currency: pass `currency` where a call has it.
        self.storefront = StorefrontApi(self._send)
        # Webhook setup (/v2/webhooks): where Waysdrop sends events. Secret key only.
        # None of it takes the display currency.
        self.webhooks = WebhooksApi(self._send)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> WaysdropClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def list_countries(self, *, search: str | None = None, limit: int | None = None) -> list[CountryLocation]:
        return cast(
            list[CountryLocation],
            self._send(_get("/api/countries", self._display_currency, search=search, limit=limit)),
        )

    def list_states(self, *, search: str | None = None, limit: int | None = None) -> list[StateLocation]:
        return cast(
            list[StateLocation], self._send(_get("/api/states", self._display_currency, search=search, limit=limit))
        )

    def list_cities(self, *, search: str | None = None, limit: int | None = None) -> list[CityLocation]:
        return cast(
            list[CityLocation], self._send(_get("/api/cities", self._display_currency, search=search, limit=limit))
        )

    def get_route(self, origin: dict, destination: dict) -> RouteDataResponse:
        return cast(
            RouteDataResponse,
            self._send(_post("/api/route", {"origin": origin, "destination": destination}, self._display_currency)),
        )

    def list_fleet_types(self) -> list[FleetType]:
        return cast(list[FleetType], self._send(_get("/api/fleet-types", self._display_currency)))

    def get_pricing(self, body: dict, *, currency: str | None = None) -> PricingResponse:
        return cast(PricingResponse, self._send(_priced_post("/api/pricing", body, self._display_currency, currency)))

    def create_delivery_request(
        self, body: dict, *, currency: str | None = None, idempotency_key: str | None = None
    ) -> CreateDeliveryResponse:
        """Create a delivery (`POST /api/request`).

        `idempotency_key` (optional, ^[A-Za-z0-9_.:-]{1,255}$, checked before any request) makes a
        retry safe: use a new key for each delivery, and the same key with the same body on every
        retry of it. You then get the first delivery back and are charged once. The same key with
        another body is a 409 `IDEMPOTENCY_KEY_REUSED`: nothing is created or charged. Without a
        key, every call creates a delivery.
        """
        return cast(
            CreateDeliveryResponse,
            self._send(_create_delivery_request(body, self._display_currency, currency, idempotency_key)),
        )

    def cancel_delivery_request(self, delivery_id: str) -> CancelDeliveryResponse:
        return cast(CancelDeliveryResponse, self._send(_cancel_delivery_request(delivery_id, self._display_currency)))

    def resend_collection_link(self, delivery_id: str) -> ResendCollectionLinkResponse:
        """Send the pickup contact a new link to confirm the courier's code; the old link stops
        working. 1 a minute and 5 a day per pickup.

        Raises `WaysdropError` with `COLLECTION_NOT_READY` (no courier yet: the link is sent by
        itself once one takes the delivery), `COLLECTION_LINK_NOT_NEEDED` (see `err.reason`) or
        `COLLECTION_LINK_LIMIT` (wait `err.retry_after_seconds`). Secret key only."""
        return cast(ResendCollectionLinkResponse, self._send(_resend_collection_link(delivery_id)))

    def create_or_update_package(
        self, body: CreatePackageBody | EditPackageBody, *, currency: str | None = None
    ) -> DeliveryPackage:
        """Create (weight {value, unit} required) or edit a package. `size` was removed in API 3.0.0."""
        return cast(
            DeliveryPackage, self._send(_priced_post("/api/package", dict(body), self._display_currency, currency))
        )

    def delete_package(self, package_id: str) -> None:
        self._send(_delete_package(package_id))

    def upload_images(self, files: Sequence[ImageFile]) -> UploadImagesResponse:
        """Upload photos of packages (`POST /file/bulk-upload`): 1 to 7 images of up to 9 MB
        each, as JPG, PNG, WebP, GIF or AVIF. An image is its bytes, a binary file (opened with
        "rb") or a `pathlib.Path`. `urls` has one entry per image, in your order.

        A wrong file raises `ValueError` (`TypeError` for something that is no file) before
        anything is sent. One billed call, however many images it has."""
        return cast(UploadImagesResponse, self._send(_upload_images(files)))

    def list_packages(self, *, currency: str | None = None) -> list[DeliveryPackage]:
        return cast(list[DeliveryPackage], self._send(_get("/api/packages", self._display_currency, currency=currency)))

    def get_wallet(self, *, currency: str | None = None) -> MerchantWallet:
        return cast(MerchantWallet, self._send(_get("/api/wallet", self._display_currency, currency=currency)))

    def create_payment_checkout(self, body: dict, *, currency: str | None = None) -> PaymentCheckoutResponse:
        return cast(
            PaymentCheckoutResponse,
            self._send(_priced_post("/api/payments/checkout", body, self._display_currency, currency)),
        )

    def get_account(self) -> AccountSummary:
        return cast(AccountSummary, self._send(_get("/api/account", self._display_currency)))

    def get_exchange_rate(self, from_currency: str, to_currency: str) -> ExchangeRateResponse:
        return cast(
            ExchangeRateResponse, self._send(_exchange_rate(from_currency, to_currency, self._display_currency))
        )

    def convert_currency(self, amount: float, from_currency: str, to_currency: str) -> ConvertCurrencyResponse:
        return cast(
            ConvertCurrencyResponse,
            self._send(_convert_currency(amount, from_currency, to_currency, self._display_currency)),
        )

    def list_deliveries(
        self,
        *,
        status: str | None = None,
        search: str | None = None,
        page: int | None = None,
        limit: int | None = None,
        currency: str | None = None,
        external_reference: str | None = None,
    ) -> ListDeliveriesResponse:
        return cast(
            ListDeliveriesResponse,
            self._send(
                _list_deliveries(self._display_currency, status, search, page, limit, currency, external_reference)
            ),
        )

    def get_delivery(self, delivery_id: str, *, currency: str | None = None) -> DeliveryDetail:
        return cast(DeliveryDetail, self._send(_get_delivery(delivery_id, self._display_currency, currency)))

    def quote_multi_stop_delivery(self, body: DeliveryStopsRequest) -> MultiStopQuote:
        """Price up to 10 pickups and 20 drop-offs as one delivery (`POST /api/deliveries/quote`).
        Free. Sends the body as given: no currency in the query or the body, no idempotency key."""
        return cast(MultiStopQuote, self._send(_quote_multi_stop(body)))

    def create_multi_stop_delivery(
        self,
        body: CreateMultiStopDelivery,
        *,
        idempotency_key: str,
        currency: str | None = None,
    ) -> MultiStopDeliveryResult:
        """Book a quote (`quoteId`) or the stops (`pickups` + `dropoffs`) (`POST /api/deliveries`).

        `idempotency_key` is required (^[A-Za-z0-9_.:-]{1,255}$, checked before any request):
        use one per booking and reuse it on every retry. The same key with another body is a
        409 `IDEMPOTENCY_KEY_REUSED`: use a new key for a new booking. `currency` goes in the
        query (else the client's display currency); the body never carries a currency.
        """
        return cast(
            MultiStopDeliveryResult,
            self._send(_create_multi_stop(body, idempotency_key, self._display_currency, currency)),
        )

    def get_payment_by_external_reference(self, external_reference: str) -> PaymentByExternalReferenceResponse:
        return cast(
            PaymentByExternalReferenceResponse,
            self._send(_payment_by_reference(external_reference, self._display_currency)),
        )

    def _send(self, call: Union[_Call, StorefrontCall]) -> object:
        return _data_of(self._client.request(**self._http_args(call, self._client)))


def _data_of(response: httpx.Response) -> object:
    """The `data` of an answer, or the `WaysdropError` it stands for. Sync and async alike."""
    status = response.status_code
    if status == 204:
        return None

    fault, data = read_answer(status, response.content)
    retry_after = response.headers.get("Retry-After")
    call_id = response.headers.get("X-Correlation-Id")
    if fault is not None:
        raise WaysdropError(
            fault,
            status_code=status,
            retry_after_seconds=retry_after_header(retry_after),
            correlation_id=call_id,
        )

    if not response.is_success:
        raise waysdrop_error_from(
            data,
            status_code=status,
            reason_phrase=response.reason_phrase,
            retry_after=retry_after,
            correlation_id=call_id,
        )

    if isinstance(data, dict) and data.get("success") is True and "data" in data:
        return data["data"]
    return data


class AsyncWaysdropClient(_ClientBase):
    """`WaysdropClient` for asyncio: the same calls, awaited. Close it with `aclose()`, or
    use `async with`."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
        display_currency: str | None = None,
        correlation_id: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, display_currency, correlation_id)
        self._client = client or httpx.AsyncClient(timeout=timeout)
        # The Storefront API (/api/stores). Its routes never take the display currency.
        self.storefront = AsyncStorefrontApi(self._send)
        # Webhook setup (/v2/webhooks). Its routes never take the display currency.
        self.webhooks = AsyncWebhooksApi(self._send)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncWaysdropClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def list_countries(self, *, search: str | None = None, limit: int | None = None) -> list[CountryLocation]:
        """Async `WaysdropClient.list_countries`."""
        return cast(
            list[CountryLocation],
            await self._send(_get("/api/countries", self._display_currency, search=search, limit=limit)),
        )

    async def list_states(self, *, search: str | None = None, limit: int | None = None) -> list[StateLocation]:
        """Async `WaysdropClient.list_states`."""
        return cast(
            list[StateLocation],
            await self._send(_get("/api/states", self._display_currency, search=search, limit=limit)),
        )

    async def list_cities(self, *, search: str | None = None, limit: int | None = None) -> list[CityLocation]:
        """Async `WaysdropClient.list_cities`."""
        return cast(
            list[CityLocation],
            await self._send(_get("/api/cities", self._display_currency, search=search, limit=limit)),
        )

    async def get_route(self, origin: dict, destination: dict) -> RouteDataResponse:
        """Async `WaysdropClient.get_route`."""
        return cast(
            RouteDataResponse,
            await self._send(
                _post("/api/route", {"origin": origin, "destination": destination}, self._display_currency)
            ),
        )

    async def list_fleet_types(self) -> list[FleetType]:
        """Async `WaysdropClient.list_fleet_types`."""
        return cast(list[FleetType], await self._send(_get("/api/fleet-types", self._display_currency)))

    async def get_pricing(self, body: dict, *, currency: str | None = None) -> PricingResponse:
        """Async `WaysdropClient.get_pricing`."""
        return cast(
            PricingResponse, await self._send(_priced_post("/api/pricing", body, self._display_currency, currency))
        )

    async def create_delivery_request(
        self, body: dict, *, currency: str | None = None, idempotency_key: str | None = None
    ) -> CreateDeliveryResponse:
        """Async `WaysdropClient.create_delivery_request`."""
        return cast(
            CreateDeliveryResponse,
            await self._send(_create_delivery_request(body, self._display_currency, currency, idempotency_key)),
        )

    async def cancel_delivery_request(self, delivery_id: str) -> CancelDeliveryResponse:
        """Async `WaysdropClient.cancel_delivery_request`."""
        return cast(
            CancelDeliveryResponse, await self._send(_cancel_delivery_request(delivery_id, self._display_currency))
        )

    async def resend_collection_link(self, delivery_id: str) -> ResendCollectionLinkResponse:
        """Async `WaysdropClient.resend_collection_link`."""
        return cast(ResendCollectionLinkResponse, await self._send(_resend_collection_link(delivery_id)))

    async def create_or_update_package(
        self, body: CreatePackageBody | EditPackageBody, *, currency: str | None = None
    ) -> DeliveryPackage:
        """Async `WaysdropClient.create_or_update_package`."""
        return cast(
            DeliveryPackage,
            await self._send(_priced_post("/api/package", dict(body), self._display_currency, currency)),
        )

    async def delete_package(self, package_id: str) -> None:
        """Async `WaysdropClient.delete_package`."""
        await self._send(_delete_package(package_id))

    async def upload_images(self, files: Sequence[ImageFile]) -> UploadImagesResponse:
        """Async `WaysdropClient.upload_images`."""
        # Reading the files and building the form would block the event loop.
        call = await asyncio.to_thread(_upload_images, files)
        return cast(UploadImagesResponse, await self._send(call))

    async def list_packages(self, *, currency: str | None = None) -> list[DeliveryPackage]:
        """Async `WaysdropClient.list_packages`."""
        return cast(
            list[DeliveryPackage], await self._send(_get("/api/packages", self._display_currency, currency=currency))
        )

    async def get_wallet(self, *, currency: str | None = None) -> MerchantWallet:
        """Async `WaysdropClient.get_wallet`."""
        return cast(MerchantWallet, await self._send(_get("/api/wallet", self._display_currency, currency=currency)))

    async def create_payment_checkout(self, body: dict, *, currency: str | None = None) -> PaymentCheckoutResponse:
        """Async `WaysdropClient.create_payment_checkout`."""
        return cast(
            PaymentCheckoutResponse,
            await self._send(_priced_post("/api/payments/checkout", body, self._display_currency, currency)),
        )

    async def get_account(self) -> AccountSummary:
        """Async `WaysdropClient.get_account`."""
        return cast(AccountSummary, await self._send(_get("/api/account", self._display_currency)))

    async def get_exchange_rate(self, from_currency: str, to_currency: str) -> ExchangeRateResponse:
        """Async `WaysdropClient.get_exchange_rate`."""
        return cast(
            ExchangeRateResponse, await self._send(_exchange_rate(from_currency, to_currency, self._display_currency))
        )

    async def convert_currency(self, amount: float, from_currency: str, to_currency: str) -> ConvertCurrencyResponse:
        """Async `WaysdropClient.convert_currency`."""
        return cast(
            ConvertCurrencyResponse,
            await self._send(_convert_currency(amount, from_currency, to_currency, self._display_currency)),
        )

    async def list_deliveries(
        self,
        *,
        status: str | None = None,
        search: str | None = None,
        page: int | None = None,
        limit: int | None = None,
        currency: str | None = None,
        external_reference: str | None = None,
    ) -> ListDeliveriesResponse:
        """Async `WaysdropClient.list_deliveries`."""
        return cast(
            ListDeliveriesResponse,
            await self._send(
                _list_deliveries(self._display_currency, status, search, page, limit, currency, external_reference)
            ),
        )

    async def get_delivery(self, delivery_id: str, *, currency: str | None = None) -> DeliveryDetail:
        """Async `WaysdropClient.get_delivery`."""
        return cast(DeliveryDetail, await self._send(_get_delivery(delivery_id, self._display_currency, currency)))

    async def quote_multi_stop_delivery(self, body: DeliveryStopsRequest) -> MultiStopQuote:
        """Async `WaysdropClient.quote_multi_stop_delivery`."""
        return cast(MultiStopQuote, await self._send(_quote_multi_stop(body)))

    async def create_multi_stop_delivery(
        self,
        body: CreateMultiStopDelivery,
        *,
        idempotency_key: str,
        currency: str | None = None,
    ) -> MultiStopDeliveryResult:
        """Async `WaysdropClient.create_multi_stop_delivery`."""
        return cast(
            MultiStopDeliveryResult,
            await self._send(_create_multi_stop(body, idempotency_key, self._display_currency, currency)),
        )

    async def get_payment_by_external_reference(self, external_reference: str) -> PaymentByExternalReferenceResponse:
        """Async `WaysdropClient.get_payment_by_external_reference`."""
        return cast(
            PaymentByExternalReferenceResponse,
            await self._send(_payment_by_reference(external_reference, self._display_currency)),
        )

    async def _send(self, call: Union[_Call, StorefrontCall]) -> object:
        return _data_of(await self._client.request(**self._http_args(call, self._client)))
