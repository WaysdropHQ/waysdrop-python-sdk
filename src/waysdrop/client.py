from __future__ import annotations

import re
from typing import Any, Mapping, Optional, cast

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
    ListDeliveriesResponse,
    ConvertCurrencyResponse,
    PaymentCheckoutResponse,
    PaymentByExternalReferenceResponse,
    MultiStopQuote,
    DeliveryStopsRequest,
    MultiStopDeliveryResult,
    CreateMultiStopDelivery,
)
from waysdrop._address import check_address, path_id
from waysdrop._answer import read_answer, time_limit
from waysdrop._secret import Secret
from waysdrop.errors import WaysdropError, infer_base_url, retry_after_header, validate_api_key, waysdrop_error_from
from waysdrop.storefront import AsyncStorefrontApi, StorefrontApi, StorefrontCall

_IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9_.:-]{1,255}")


def _check_idempotency_key(key: object) -> str:
    """The key, or a TypeError / ValueError before any request is sent."""
    if not isinstance(key, str):
        raise TypeError("idempotency_key must be a string")
    if not _IDEMPOTENCY_KEY.fullmatch(key):
        raise ValueError("idempotency_key must match ^[A-Za-z0-9_.:-]{1,255}$")
    return key


class WaysdropClient:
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
        validate_api_key(api_key)
        # Wrapped, so printing or dumping the client never shows the key.
        self._api_key = Secret(api_key)
        self._base_url = check_address(base_url or infer_base_url(api_key), "base_url")
        self._timeout = timeout
        self._display_currency = display_currency
        self._correlation_id = correlation_id
        self._client = client or httpx.Client(timeout=timeout)
        # The Storefront API (/api/stores): sell your own stores on your own site. Secret key only.
        # Its routes never take the client's display currency: pass `currency` where a call has it.
        self.storefront = StorefrontApi(self._storefront_send)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> WaysdropClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def list_countries(self, *, search: str | None = None, limit: int | None = None) -> list[CountryLocation]:
        return cast(list[CountryLocation], self._get("/api/countries", search=search, limit=limit))

    def list_states(self, *, search: str | None = None, limit: int | None = None) -> list[StateLocation]:
        return cast(list[StateLocation], self._get("/api/states", search=search, limit=limit))

    def list_cities(self, *, search: str | None = None, limit: int | None = None) -> list[CityLocation]:
        return cast(list[CityLocation], self._get("/api/cities", search=search, limit=limit))

    def get_route(self, origin: dict, destination: dict) -> RouteDataResponse:
        return cast(RouteDataResponse, self._post("/api/route", {"origin": origin, "destination": destination}))

    def list_fleet_types(self) -> list[FleetType]:
        return cast(list[FleetType], self._get("/api/fleet-types"))

    def get_pricing(self, body: dict, *, currency: str | None = None) -> PricingResponse:
        return cast(PricingResponse, self._post("/api/pricing", self._with_currency(body, currency), currency=currency))

    def create_delivery_request(
        self, body: dict, *, currency: str | None = None, idempotency_key: str | None = None
    ) -> CreateDeliveryResponse:
        """Create a delivery (`POST /api/request`).

        `idempotency_key` (optional, ^[A-Za-z0-9_.:-]{1,255}$, checked before any request) makes a
        retry safe: use one per delivery and send the same one on every retry. A repeat returns the
        first delivery and charges nothing again; without a key every call creates one.
        """
        headers = None if idempotency_key is None else {"Idempotency-Key": _check_idempotency_key(idempotency_key)}
        return cast(
            CreateDeliveryResponse,
            self._post_json(
                "/api/request", self._with_currency(body, currency), currency=currency, headers=headers
            ),
        )

    def cancel_delivery_request(self, delivery_id: str) -> CancelDeliveryResponse:
        return cast(CancelDeliveryResponse, self._post(f"/api/request/{path_id(delivery_id, 'delivery_id')}/cancel", {}))

    def create_or_update_package(
        self, body: CreatePackageBody | EditPackageBody, *, currency: str | None = None
    ) -> DeliveryPackage:
        """Create (weight {value, unit} required) or edit a package. `size` was removed in API 3.0.0."""
        return cast(
            DeliveryPackage,
            self._post("/api/package", self._with_currency(dict(body), currency), currency=currency),
        )

    def delete_package(self, package_id: str) -> None:
        self._request("DELETE", f"/api/package/{path_id(package_id, 'package_id')}")

    def list_packages(self, *, currency: str | None = None) -> list[DeliveryPackage]:
        return cast(list[DeliveryPackage], self._get("/api/packages", currency=currency))

    def get_wallet(self, *, currency: str | None = None) -> MerchantWallet:
        return cast(MerchantWallet, self._get("/api/wallet", currency=currency))

    def create_payment_checkout(self, body: dict, *, currency: str | None = None) -> PaymentCheckoutResponse:
        return cast(PaymentCheckoutResponse, self._post("/api/payments/checkout", self._with_currency(body, currency), currency=currency))

    def get_account(self) -> AccountSummary:
        return cast(AccountSummary, self._get("/api/account"))

    def get_exchange_rate(self, from_currency: str, to_currency: str) -> ExchangeRateResponse:
        # `from` is a Python keyword, so the two names go in as a dict.
        pair: dict[str, object] = {"from": from_currency, "to": to_currency}
        return cast(ExchangeRateResponse, self._get("/api/exchange-rate", **pair))

    def convert_currency(self, amount: float, from_currency: str, to_currency: str) -> ConvertCurrencyResponse:
        pair: dict[str, object] = {"from": from_currency, "to": to_currency}
        return cast(ConvertCurrencyResponse, self._get("/api/convert", amount=amount, **pair))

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
            self._get(
                "/api/deliveries",
                status=status,
                search=search,
                page=page,
                limit=limit,
                currency=currency,
                externalReference=external_reference,
            ),
        )

    def get_delivery(self, delivery_id: str, *, currency: str | None = None) -> DeliveryDetail:
        return cast(DeliveryDetail, self._get(f"/api/deliveries/{path_id(delivery_id, 'delivery_id')}", currency=currency))

    def quote_multi_stop_delivery(self, body: DeliveryStopsRequest) -> MultiStopQuote:
        """Price up to 10 pickups and 20 drop-offs as one delivery (`POST /api/deliveries/quote`).
        Free. Sends the body as given: no currency in the query or the body, no idempotency key."""
        return cast(MultiStopQuote, self._request("POST", "/api/deliveries/quote", json=cast(dict, body)))

    def create_multi_stop_delivery(
        self,
        body: CreateMultiStopDelivery,
        *,
        idempotency_key: str,
        currency: str | None = None,
    ) -> MultiStopDeliveryResult:
        """Book a quote (`quoteId`) or the stops (`pickups` + `dropoffs`) (`POST /api/deliveries`).

        `idempotency_key` is required (^[A-Za-z0-9_.:-]{1,255}$, checked before any request):
        use one per booking and reuse it on every retry. `currency` goes in the query (else
        the client's display currency); the body never carries a currency.
        """
        key = _check_idempotency_key(idempotency_key)
        return cast(
            MultiStopDeliveryResult,
            self._post_json("/api/deliveries", cast(dict, body), currency=currency, headers={"Idempotency-Key": key}),
        )

    def get_payment_by_external_reference(
        self, external_reference: str
    ) -> PaymentByExternalReferenceResponse:
        encoded = path_id(external_reference, "external_reference")
        return cast(
            PaymentByExternalReferenceResponse,
            self._get(f"/api/payments/by-external-reference/{encoded}"),
        )

    def _storefront_send(self, call: StorefrontCall) -> object:
        return self._request(
            call.method,
            call.path,
            params=call.params,
            json=cast("dict | None", call.body),
            headers=call.headers,
            display_currency=False,
        )

    def _with_currency(self, body: dict, currency: str | None) -> dict:
        c = currency or self._display_currency
        if c and "currency" not in body:
            return {**body, "currency": c}
        return body

    def _get(self, path: str, **params: object) -> object:
        return self._request("GET", path, params={k: v for k, v in params.items() if v is not None})

    def _post(self, path: str, body: dict, *, currency: str | None = None) -> object:
        return self._post_json(path, body, currency=currency)

    def _post_json(
        self,
        path: str,
        body: dict,
        *,
        currency: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> object:
        params: dict[str, str] = {}
        c = currency or self._display_currency
        if c:
            params["currency"] = c
        return self._request("POST", path, json=body, params=params or None, headers=headers)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: dict | None = None,
        headers: Mapping[str, str] | None = None,
        display_currency: bool = True,
    ) -> object:
        # Caller headers first, so they can never override auth.
        headers = {**(headers or {}), "api-key": self._api_key.reveal(), "Accept": "application/json"}
        if self._correlation_id:
            headers["X-Correlation-Id"] = self._correlation_id

        query = dict(params or {})
        if display_currency and method == "GET" and self._display_currency and "currency" not in query:
            query.setdefault("currency", self._display_currency)

        response = self._client.request(
            method,
            f"{self._base_url}{path}",
            headers=headers,
            params=cast(Any, query) or None,
            json=json,
            # Followed, a redirect would carry the key to another address.
            follow_redirects=False,
            timeout=cast(Any, time_limit(self._client, self._timeout)),
        )
        return _data_of(response)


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


class AsyncWaysdropClient:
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
        validate_api_key(api_key)
        # Wrapped, so printing or dumping the client never shows the key.
        self._api_key = Secret(api_key)
        self._base_url = check_address(base_url or infer_base_url(api_key), "base_url")
        self._timeout = timeout
        self._display_currency = display_currency
        self._correlation_id = correlation_id
        self._client = client or httpx.AsyncClient(timeout=timeout)
        # The Storefront API (/api/stores). Its routes never take the display currency.
        self.storefront = AsyncStorefrontApi(self._storefront_send)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_account(self) -> AccountSummary:
        return cast(AccountSummary, await self._arequest("GET", "/api/account"))

    async def list_fleet_types(self) -> list[FleetType]:
        return cast(list[FleetType], await self._arequest("GET", "/api/fleet-types"))

    async def quote_multi_stop_delivery(self, body: DeliveryStopsRequest) -> MultiStopQuote:
        """Async `WaysdropClient.quote_multi_stop_delivery`."""
        return cast(MultiStopQuote, await self._arequest("POST", "/api/deliveries/quote", json=cast(dict, body)))

    async def create_multi_stop_delivery(
        self,
        body: CreateMultiStopDelivery,
        *,
        idempotency_key: str,
        currency: str | None = None,
    ) -> MultiStopDeliveryResult:
        """Async `WaysdropClient.create_multi_stop_delivery`."""
        key = _check_idempotency_key(idempotency_key)
        c = currency or self._display_currency
        return cast(
            MultiStopDeliveryResult,
            await self._arequest(
                "POST",
                "/api/deliveries",
                params={"currency": c} if c else None,
                json=cast(dict, body),
                headers={"Idempotency-Key": key},
            ),
        )

    async def _storefront_send(self, call: StorefrontCall) -> object:
        return await self._arequest(
            call.method,
            call.path,
            params=call.params,
            json=cast("dict | None", call.body),
            headers=call.headers,
        )

    async def _arequest(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: dict | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> object:
        # Caller headers first, so they can never override auth.
        headers = {**(headers or {}), "api-key": self._api_key.reveal(), "Accept": "application/json"}
        if self._correlation_id:
            headers["X-Correlation-Id"] = self._correlation_id

        response = await self._client.request(
            method,
            f"{self._base_url}{path}",
            headers=headers,
            params=cast(Any, params),
            json=json,
            follow_redirects=False,
            timeout=cast(Any, time_limit(self._client, self._timeout)),
        )
        return _data_of(response)
