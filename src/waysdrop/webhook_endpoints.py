"""Webhook setup (`client.webhooks`, `/v2/webhooks`): tell Waysdrop which address of yours to
call when something happens, see what was sent, and send it again. Secret key only, from your
server; none of it is billed. To check a webhook you receive, use `construct_webhook_event_v2`.

Transport rules, for every call here:

- No display currency and no `Idempotency-Key`. Nothing is retried for you.
- Errors are `WaysdropError` with the code in `.code` (see `WEBHOOK_ERROR_STATUS`). For a refused
  key or a limit, `.code` is a general one and `.reason` says exactly what is wrong.
- The answers with a `secret` are plain dicts: don't log them.
"""

from __future__ import annotations

from typing import Mapping, Optional, cast

from waysdrop._address import path_id
from waysdrop.storefront import SendAsync, SendSync, StorefrontCall, _iso_utc, _query
from waysdrop.webhook_endpoint_types import (
    CreateWebhookEndpoint,
    ReplayWebhooks,
    UpdateWebhookEndpoint,
    WebhookDelivery,
    WebhookDeliveryDetail,
    WebhookDeliveryPage,
    WebhookDeliveryStatus,
    WebhookEndpoint,
    WebhookEndpointCreated,
    WebhookEndpointDeleted,
    WebhookEndpointList,
    WebhookEndpointUpdated,
    WebhookEventCatalogue,
    WebhookPingSent,
    WebhookReplayQueued,
    WebhookSecretRotated,
)

_ENDPOINTS = "/v2/webhooks/endpoints"


# ---------------------------------------------------------------- call builders (pure)


def _endpoint_path(endpoint_id: str, rest: str = "") -> str:
    return f"{_ENDPOINTS}/{path_id(endpoint_id, 'endpoint_id')}{rest}"


def _delivery_path(delivery_id: str, rest: str = "") -> str:
    return f"/v2/webhooks/deliveries/{path_id(delivery_id, 'delivery_id')}{rest}"


def _list_event_types() -> StorefrontCall:
    return StorefrontCall("GET", "/v2/webhooks/event-types")


def _create_endpoint(body: CreateWebhookEndpoint) -> StorefrontCall:
    return StorefrontCall("POST", _ENDPOINTS, body=cast(Mapping[str, object], body))


def _list_endpoints() -> StorefrontCall:
    return StorefrontCall("GET", _ENDPOINTS)


def _get_endpoint(endpoint_id: str) -> StorefrontCall:
    return StorefrontCall("GET", _endpoint_path(endpoint_id))


def _update_endpoint(endpoint_id: str, body: UpdateWebhookEndpoint) -> StorefrontCall:
    return StorefrontCall("PATCH", _endpoint_path(endpoint_id), body=cast(Mapping[str, object], body))


def _delete_endpoint(endpoint_id: str) -> StorefrontCall:
    return StorefrontCall("DELETE", _endpoint_path(endpoint_id))


def _rotate_secret(endpoint_id: str, expires_in_seconds: Optional[int]) -> StorefrontCall:
    # Always an object. 0 means "stop the old secret at once", so it is sent.
    body = {} if expires_in_seconds is None else {"expiresInSeconds": expires_in_seconds}
    return StorefrontCall("POST", _endpoint_path(endpoint_id, "/secret/rotate"), body=body)


def _ping(endpoint_id: str) -> StorefrontCall:
    return StorefrontCall("POST", _endpoint_path(endpoint_id, "/ping"))


def _list_deliveries(
    endpoint_id: str,
    limit: Optional[int],
    cursor: Optional[str],
    status: Optional[WebhookDeliveryStatus],
    event_type: Optional[str],
) -> StorefrontCall:
    params = _query(limit=limit, cursor=cursor, status=status, eventType=event_type)
    return StorefrontCall("GET", _endpoint_path(endpoint_id, "/deliveries"), params=params)


def _replay(endpoint_id: str, body: ReplayWebhooks) -> StorefrontCall:
    # A copy: the caller's dict keeps its datetimes.
    sent: dict[str, object] = {**body, "from": _iso_utc(body["from"]), "to": _iso_utc(body["to"])}
    return StorefrontCall("POST", _endpoint_path(endpoint_id, "/replay"), body=sent)


def _get_delivery(delivery_id: str) -> StorefrontCall:
    return StorefrontCall("GET", _delivery_path(delivery_id))


def _resend_delivery(delivery_id: str) -> StorefrontCall:
    return StorefrontCall("POST", _delivery_path(delivery_id, "/resend"))


# ---------------------------------------------------------------- sync and async


class WebhooksApi:
    """`client.webhooks`: set up where Waysdrop sends events."""

    def __init__(self, send: SendSync) -> None:
        self._send = send

    def list_event_types(self) -> WebhookEventCatalogue:
        """Every event type an endpoint can be sent, with what it means."""
        return cast(WebhookEventCatalogue, self._send(_list_event_types()))

    def create_endpoint(self, body: CreateWebhookEndpoint) -> WebhookEndpointCreated:
        """Adds an address. Save `secret` at once: it is shown only here. Not safe to repeat: a
        second call makes a second endpoint, so after a lost answer look in `list_endpoints`
        first. At most 16 per account."""
        return cast(WebhookEndpointCreated, self._send(_create_endpoint(body)))

    def list_endpoints(self) -> WebhookEndpointList:
        """All your endpoints, newest first. There are no pages."""
        return cast(WebhookEndpointList, self._send(_list_endpoints()))

    def get_endpoint(self, endpoint_id: str) -> WebhookEndpoint:
        """One endpoint."""
        return cast(WebhookEndpoint, self._send(_get_endpoint(endpoint_id)))

    def update_endpoint(self, endpoint_id: str, body: UpdateWebhookEndpoint) -> WebhookEndpointUpdated:
        """Changes the fields you send. `"description": None` removes the note."""
        return cast(WebhookEndpointUpdated, self._send(_update_endpoint(endpoint_id, body)))

    def delete_endpoint(self, endpoint_id: str) -> WebhookEndpointDeleted:
        """Deletes it for good. A second time is a 404 `WEBHOOK_ENDPOINT_NOT_FOUND`."""
        return cast(WebhookEndpointDeleted, self._send(_delete_endpoint(endpoint_id)))

    def rotate_secret(self, endpoint_id: str, *, expires_in_seconds: Optional[int] = None) -> WebhookSecretRotated:
        """Makes a new signing secret, shown only here. The old one goes on signing for a day, or
        `expires_in_seconds` (0 to 604800; 0 stops it at once): check with both until then."""
        return cast(WebhookSecretRotated, self._send(_rotate_secret(endpoint_id, expires_in_seconds)))

    def ping(self, endpoint_id: str) -> WebhookPingSent:
        """Sends a test event of type `ping`. At most 5 a minute per endpoint."""
        return cast(WebhookPingSent, self._send(_ping(endpoint_id)))

    def list_deliveries(
        self,
        endpoint_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        status: Optional[WebhookDeliveryStatus] = None,
        event_type: Optional[str] = None,
    ) -> WebhookDeliveryPage:
        """What was sent to an endpoint, or is waiting. `limit` is 1 to 50 (default 20), `cursor`
        is `page["nextCursor"]` of the page before."""
        call = _list_deliveries(endpoint_id, limit, cursor, status, event_type)
        return cast(WebhookDeliveryPage, self._send(call))

    def replay(self, endpoint_id: str, body: ReplayWebhooks) -> WebhookReplayQueued:
        """Sends past events again, for example after your server was down. At most 500 a call:
        while `nextFrom` is not None, call again with it as `from`. Your address can get an event
        it already has: skip those by `event.id`."""
        return cast(WebhookReplayQueued, self._send(_replay(endpoint_id, body)))

    def get_delivery(self, delivery_id: str) -> WebhookDeliveryDetail:
        """One delivery, with the exact body we sent. Accepted ones are kept 28 days."""
        return cast(WebhookDeliveryDetail, self._send(_get_delivery(delivery_id)))

    def resend_delivery(self, delivery_id: str) -> WebhookDelivery:
        """Sends one delivery again now, whatever became of it before."""
        return cast(WebhookDelivery, self._send(_resend_delivery(delivery_id)))


class AsyncWebhooksApi:
    """Async `WebhooksApi`."""

    def __init__(self, send: SendAsync) -> None:
        self._send = send

    async def list_event_types(self) -> WebhookEventCatalogue:
        """Async `WebhooksApi.list_event_types`."""
        return cast(WebhookEventCatalogue, await self._send(_list_event_types()))

    async def create_endpoint(self, body: CreateWebhookEndpoint) -> WebhookEndpointCreated:
        """Async `WebhooksApi.create_endpoint`."""
        return cast(WebhookEndpointCreated, await self._send(_create_endpoint(body)))

    async def list_endpoints(self) -> WebhookEndpointList:
        """Async `WebhooksApi.list_endpoints`."""
        return cast(WebhookEndpointList, await self._send(_list_endpoints()))

    async def get_endpoint(self, endpoint_id: str) -> WebhookEndpoint:
        """Async `WebhooksApi.get_endpoint`."""
        return cast(WebhookEndpoint, await self._send(_get_endpoint(endpoint_id)))

    async def update_endpoint(self, endpoint_id: str, body: UpdateWebhookEndpoint) -> WebhookEndpointUpdated:
        """Async `WebhooksApi.update_endpoint`."""
        return cast(WebhookEndpointUpdated, await self._send(_update_endpoint(endpoint_id, body)))

    async def delete_endpoint(self, endpoint_id: str) -> WebhookEndpointDeleted:
        """Async `WebhooksApi.delete_endpoint`."""
        return cast(WebhookEndpointDeleted, await self._send(_delete_endpoint(endpoint_id)))

    async def rotate_secret(
        self, endpoint_id: str, *, expires_in_seconds: Optional[int] = None
    ) -> WebhookSecretRotated:
        """Async `WebhooksApi.rotate_secret`."""
        return cast(WebhookSecretRotated, await self._send(_rotate_secret(endpoint_id, expires_in_seconds)))

    async def ping(self, endpoint_id: str) -> WebhookPingSent:
        """Async `WebhooksApi.ping`."""
        return cast(WebhookPingSent, await self._send(_ping(endpoint_id)))

    async def list_deliveries(
        self,
        endpoint_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        status: Optional[WebhookDeliveryStatus] = None,
        event_type: Optional[str] = None,
    ) -> WebhookDeliveryPage:
        """Async `WebhooksApi.list_deliveries`."""
        call = _list_deliveries(endpoint_id, limit, cursor, status, event_type)
        return cast(WebhookDeliveryPage, await self._send(call))

    async def replay(self, endpoint_id: str, body: ReplayWebhooks) -> WebhookReplayQueued:
        """Async `WebhooksApi.replay`."""
        return cast(WebhookReplayQueued, await self._send(_replay(endpoint_id, body)))

    async def get_delivery(self, delivery_id: str) -> WebhookDeliveryDetail:
        """Async `WebhooksApi.get_delivery`."""
        return cast(WebhookDeliveryDetail, await self._send(_get_delivery(delivery_id)))

    async def resend_delivery(self, delivery_id: str) -> WebhookDelivery:
        """Async `WebhooksApi.resend_delivery`."""
        return cast(WebhookDelivery, await self._send(_resend_delivery(delivery_id)))
