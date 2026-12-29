"""Types of webhook setup (`client.webhooks`, `/v2/webhooks`).

Field for field the same as the Node SDK's `src/webhook-endpoints.ts`.

- A field the API sends as `null` is `Optional[...]` (the key is always there).
- A field that can be left out of the JSON is `NotRequired`.
- What comes back from the server is open (`Union[Literal[...], str]`): an unknown value is
  still a valid response. What you send is a closed `Literal`.
"""

from __future__ import annotations

import sys
from datetime import datetime
from typing import Literal, Optional, Union

if sys.version_info >= (3, 11):
    from typing import NotRequired, TypedDict
else:
    from typing_extensions import NotRequired, TypedDict

# `v2`: signed with the endpoint's own secret. `legacy`: the old `{event, data}` format, only on
# endpoints made from an API key's old webhook address. New endpoints are always `v2`.
WebhookEndpointFormat = Literal["v2", "legacy"]
WebhookEndpointStatus = Literal["enabled", "disabled"]
# Who switched it off. `manual`: you did. `gone`: your address answered 410.
# `failing`: your address accepted nothing for 3 days.
WebhookEndpointDisabledReason = Literal["manual", "gone", "failing"]
# `failed`: we stopped trying. `cancelled`: the endpoint was switched off or deleted before it
# could be sent.
WebhookDeliveryStatus = Literal["pending", "sending", "succeeded", "failed", "cancelled"]
# Why the last attempt failed. `HTTP_STATUS`: your address answered with an error, see
# `responseStatus`. New codes can be added.
WebhookDeliveryErrorCode = Literal[
    "TIMEOUT",
    "CONNECTION_FAILED",
    "DNS_FAILED",
    "TLS_FAILED",
    "URL_REFUSED",
    "HTTP_STATUS",
    "REDIRECT_NOT_FOLLOWED",
    "API_KEY_INACTIVE",
    "NOT_A_LEGACY_EVENT",
    "NOT_A_V2_EVENT",
    "INTERNAL_ERROR",
    "ENDPOINT_DISABLED",
    "MAX_ATTEMPTS",
    "DEADLINE_EXCEEDED",
]


class WebhookSecretInfo(TypedDict):
    """About the signing secret, never the secret itself."""

    prefix: str  # its first 10 characters, to tell two secrets apart
    createdAt: str
    previousExpiresAt: Optional[str]  # until when the secret before it still signs


class WebhookEndpoint(TypedDict):
    """An address of yours that Waysdrop sends events to."""

    id: str
    url: str
    description: Optional[str]
    # Event types, or `"*"` for every event, also the ones Waysdrop adds later.
    enabledEvents: list[str]
    apiVersion: str  # the version of the event bodies: `2026-11-25`
    format: Union[WebhookEndpointFormat, str]
    status: Union[WebhookEndpointStatus, str]
    disabledReason: Union[WebhookEndpointDisabledReason, str, None]
    disabledAt: Optional[str]
    livemode: bool  # True on the live API, False on staging
    apiKeyId: Optional[str]  # the key a `legacy` endpoint belongs to; None on `v2`
    secret: Optional[WebhookSecretInfo]  # None on a `legacy` endpoint that has none
    failingSince: Optional[str]  # since when every attempt failed; None after a success
    lastSuccessAt: Optional[str]
    createdAt: str
    updatedAt: str


class _CreateWebhookEndpointRequired(TypedDict):
    # `https`, reachable from the internet, on port 443 or 1024 to 65535, without a user name
    # or password. At most 2048 characters.
    url: str
    # 1 to 40 event types, or `"*"`. `ping` can't be chosen: it is only sent by `webhooks.ping`.
    enabledEvents: list[str]


class CreateWebhookEndpoint(_CreateWebhookEndpointRequired, total=False):
    description: str  # a note for your team, at most 280 characters
    apiVersion: str  # left out: the newest version


class UpdateWebhookEndpoint(TypedDict, total=False):
    """What to change. A field left out stays as it is."""

    url: str
    description: Optional[str]  # None removes it. An empty text changes nothing.
    enabledEvents: list[str]  # replaces the whole list
    apiVersion: str
    format: WebhookEndpointFormat  # "v2" moves a `legacy` endpoint. There is no way back.
    status: WebhookEndpointStatus  # "disabled" also cancels what was waiting to be sent


class WebhookEndpointCreated(TypedDict):
    endpoint: WebhookEndpoint
    # `whsec_...`: checks the signature. Save it now: it is never shown again. Don't log it.
    secret: str


class WebhookEndpointUpdated(TypedDict):
    endpoint: WebhookEndpoint
    # Only when a `legacy` endpoint without a secret moved to `v2`. Save it now. Don't log it.
    secret: NotRequired[str]


class WebhookEndpointList(TypedDict):
    items: list[WebhookEndpoint]


class WebhookEndpointDeleted(TypedDict):
    id: str
    deleted: bool


class WebhookSecretRotated(TypedDict):
    secret: str  # the new secret. Save it now: it is never shown again. Don't log it.
    previousExpiresAt: Optional[str]  # when the old one stops signing; None when it has


class WebhookPingSent(TypedDict):
    eventId: str
    deliveryId: str  # read it with `webhooks.get_delivery` to see how the ping went


class WebhookEventTypeInfo(TypedDict):
    type: str
    object: str  # what `data["object"]` is in this event
    description: str


class WebhookEventCatalogue(TypedDict):
    apiVersions: list[str]
    types: list[WebhookEventTypeInfo]


class WebhookDelivery(TypedDict):
    """One event on its way to one endpoint, with all its attempts."""

    id: str  # the same as the `Waysdrop-Delivery-Id` header
    endpointId: str
    eventId: str  # `evt_...`: the same as `event.id` in what you receive
    eventType: str  # on a `legacy` endpoint the old name, such as `p2p.delivery.created`
    status: Union[WebhookDeliveryStatus, str]
    attempts: int
    nextAttemptAt: Optional[str]
    lastAttemptAt: Optional[str]
    deadlineAt: str  # we stop trying at this time
    responseStatus: Optional[int]  # the HTTP status your address answered with
    latencyMs: Optional[int]
    errorCode: Union[WebhookDeliveryErrorCode, str, None]
    responseBody: Optional[str]  # the first 1024 characters of what your address answered
    createdAt: str
    updatedAt: str


class WebhookDeliveryRequest(TypedDict):
    body: Optional[str]  # the exact text we sent; None before the first attempt


class WebhookDeliveryDetail(WebhookDelivery):
    request: WebhookDeliveryRequest


class WebhookDeliveryPageInfo(TypedDict):
    limit: int
    nextCursor: Optional[str]  # None on the last page


class WebhookDeliveryPage(TypedDict):
    items: list[WebhookDelivery]  # newest first
    page: WebhookDeliveryPageInfo


ReplayWebhooks = TypedDict(
    "ReplayWebhooks",
    {
        # From this time on, at most 28 days ago. A naive datetime counts as UTC.
        "from": Union[datetime, str],
        # Up to, not including, this time: at most 7 days after `from`.
        "to": Union[datetime, str],
        # At most 40. Left out: everything the endpoint is sent.
        "types": NotRequired[list[str]],
        # `all` (default): also what your address already accepted. `undelivered`: what it never
        # accepted, or was never sent. `failed`: only what we tried to send and could not.
        "scope": NotRequired[Literal["all", "undelivered", "failed"]],
    },
)


class WebhookReplayQueued(TypedDict):
    queued: int  # how many events are on their way again
    nextFrom: Optional[str]  # there is more: call again with this as `from`. None when done.
