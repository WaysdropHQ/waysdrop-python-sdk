from __future__ import annotations

import sys
from typing import Literal, Optional, Union

# NotRequired and Required exist in `typing` only from 3.11; the package supports 3.9+,
# so older Pythons take them (and a TypedDict that understands them) from typing_extensions.
if sys.version_info >= (3, 11):
    from typing import NotRequired, TypedDict
else:
    from typing_extensions import NotRequired, TypedDict

DeliveryStatus = Literal[
    "REQUEST_CREATED",
    "ASSIGNING",
    "REASSIGNING",
    "PACKAGE_ASSIGNED",
    "AWAITING_COLLECTION",
    "PACKAGE_COLLECTED",
    "IN_TRANSIT",
    "DELIVERED",
    "CANCELLED",
    "ORDER_ASSIGNED",
    "ORDER_CONFIRMED",
    "ORDER_COLLECTED",
    "AWAITING_CONFIRMATION",
]

RouteType = Literal["INTER_CITY", "INTER_STATE", "INTER_REGION", "INTER_COUNTRY", "INTER_CONTINENT"]
# Package weight units: 1 t = 1000 kg; 1 l counts as 0.98 kg. Package size was
# removed in API 3.0.0 (a body carrying it is 400 PACKAGE_SIZE_REMOVED).
PackageWeightUnit = Literal["kg", "g", "lb", "t", "l"]
PaymentProcessor = Literal["PAYSTACK", "NOMBA", "STRIPE"]
DeliveryType = Literal["P2P", "ORDER", "ERRAND"]

WebhookEventName = Literal[
    "p2p.delivery.created",
    "p2p.delivery.cancelled",
    "errand.delivery.created",
    "errand.delivery.cancelled",
    "delivery.request.accepted",
    "delivery.request.declined",
    "delivery.awaiting.collection",
    "delivery.collected",
    "delivery.in.transit",
    "delivery.delivered",
    "delivery.reassignment.created",
    "delivery.reassignment.direct_assigned",
    "delivery.reassignment.requested",
    "delivery.reassignment.collected",
    "payment.received",
    "refund.processed",
    "order.created",
    "order.cancelled",
    "order.confirmed",
    "order.declined",
    "order.requested",
]


class DisplayMoneyLocal(TypedDict, total=False):
    currency: str
    amount: float
    symbol: str
    isStale: bool  # the exchange rate is an old one
    fromSnapshot: bool  # the rate kept when this was priced, not today's


class MinorAmount(TypedDict):
    """Money as whole minor units in a text. Not `MoneyWire`, whose field is `amountMinor`."""

    minor: str
    currency: str


class DisplayMoney(TypedDict):
    usd: float
    local: NotRequired[DisplayMoneyLocal]


class DistanceInfo(TypedDict):
    distanceKm: float
    etaSeconds: float


class GeoLocation(TypedDict, total=False):
    id: str
    addressLine1: str
    lgaOrCity: str
    state: str
    country: str
    countryCode: str
    lat: float
    lon: float
    googlePlaceId: str


class CountryLocation(TypedDict, total=False):
    value: str
    name: str
    type: Literal["INTER_COUNTRY"]
    country: str
    countryCode: str


class StateLocation(TypedDict, total=False):
    value: str
    name: str
    type: Literal["INTER_STATE"]
    state: str
    country: str
    countryCode: str


class CityLocation(TypedDict, total=False):
    locationId: str
    value: str
    country: str
    countryCode: str
    lat: float
    lon: float
    lgaOrCity: str
    state: str


class FleetType(TypedDict, total=False):
    id: str
    name: str
    icon: str | None
    description: str | None


class PricingCosts(TypedDict, total=False):
    base: float | str
    weight: float | str
    fleet: float | str
    insurance: float | str
    surcharge: float | str
    serviceFee: float | str
    deliverySubtotal: float | str
    total: float | str
    totalDisplay: DisplayMoney


class PricingResponse(TypedDict, total=False):
    distance: DistanceInfo
    routeType: RouteType
    costs: PricingCosts


class RouteDataResponse(TypedDict):
    distance: DistanceInfo
    routeType: RouteType
    origin: GeoLocation
    destination: GeoLocation


class PackageWeightInput(TypedDict):
    """One unit's weight as stated: value > 0, at most 5 decimal places (a decimal string is preferred)."""

    value: str | float
    unit: PackageWeightUnit


class _PackageFields(TypedDict, total=False):
    packageType: str
    # At most 128 characters. On edit, None clears the note; absent leaves it unchanged.
    description: str | None
    value: float
    inputCurrency: str
    image: str


class CreatePackageBody(_PackageFields):
    """`POST /api/package` create: weight is required."""

    name: str
    quantity: int
    weight: PackageWeightInput


class _PackageKey(TypedDict):
    packageId: str


class EditPackageBody(_PackageKey, _PackageFields, total=False):
    """`POST /api/package` edit: only packageId is required; absent fields are unchanged."""

    name: str
    quantity: int
    weight: PackageWeightInput


class PackageWeightDisplay(TypedDict):
    value: str
    unit: PackageWeightUnit


class PackageWeightDetail(TypedDict):
    """The weight as entered; kg (an estimate) when no unit was stored."""

    kg: str
    display: PackageWeightDisplay


class DeliveryPackage(TypedDict, total=False):
    id: str
    name: str
    quantity: int
    weight: float | str
    weightDetail: PackageWeightDetail
    value: float | str
    valueDisplay: DisplayMoney
    p2pDeliveryId: str | None


class DeliverySummary(TypedDict, total=False):
    id: str
    trackingId: str
    status: DeliveryStatus
    type: DeliveryType
    routeType: RouteType
    deliveryFee: float | str
    deliveryFeeDisplay: DisplayMoney
    origin: GeoLocation
    destination: GeoLocation


class DeliveryDetail(DeliverySummary, total=False):
    deliverySteps: list[dict[str, object]]
    proofs: list[dict[str, object]]
    fleetType: FleetType
    p2pDelivery: dict[str, object]
    courier: dict[str, object]
    # `V2` deliveries also have `stops` (in visiting order), `planVersion` and `outcome`;
    # `LEGACY` ones have none of the three. See `is_v2`.
    engine: DeliveryEngine
    stops: list[DeliveryStop]
    planVersion: Optional[int]
    outcome: Optional[DropOutcome]


def is_v2(delivery: DeliveryDetail) -> bool:
    """True for a V2 delivery, which has `stops`, `planVersion` and `outcome`."""
    return delivery.get("engine") == "V2"


class DeliveryRequestDebit(TypedDict):
    """What was taken from one wallet."""

    amount: MoneyWire  # what left that wallet, in its own currency
    covers: MoneyWire  # the part of the charge it paid, in the delivery's currency


class DeliveryRequestPackageValue(TypedDict):
    """With `payPackageValue`: the package value taken with the fee."""

    amount: MoneyWire
    debits: list[DeliveryRequestDebit]


class DeliveryRequestPayment(TypedDict):
    """Your part of the payment of a `create_delivery_request`. A retry with the same
    `idempotency_key` can leave out every key but `status`."""

    # PAID also when you owe nothing (RECIPIENT). PENDING: the CHECKOUT is not paid yet.
    status: Union[Literal["PAID", "PENDING"], str]
    # How the delivery was paid. A retry leaves it out when you owed nothing.
    method: NotRequired[Union[Literal["WALLET", "CHECKOUT"], str]]
    walletChannel: NotRequired[Union[Literal["MERCHANT"], str]]
    reference: NotRequired[str]  # as in the `payment.*` webhooks
    due: NotRequired[MoneyWire]  # your part of the delivery fee; 0 when the recipient pays it all
    debits: NotRequired[list[DeliveryRequestDebit]]
    packageValue: NotRequired[DeliveryRequestPackageValue]


class DeliveryRequestQuote(TypedDict):
    total: Optional[MoneyWire]  # the whole delivery fee, whoever pays it


class CreateDeliveryResponse(TypedDict, total=False):
    id: str
    status: str
    totalWeight: float | str
    totalValue: float | str
    deliveryId: str
    delivery: DeliverySummary
    processor: PaymentProcessor
    reference: str
    charge_currency: str
    charge_amount: float
    authorization_url: str
    checkout_url: str
    # The next three are absent when `externalReference` matched an older delivery.
    engine: Literal["V2"]
    payment: DeliveryRequestPayment
    quote: DeliveryRequestQuote


class CancelDeliveryResponse(TypedDict):
    delivery: dict[str, str]


CollectionLinkChannel = Literal["SMS", "WHATSAPP", "EMAIL"]


class ResendCollectionLinkResponse(TypedDict):
    """The new link of `resend_collection_link`."""

    # Where the link went. Ignore a channel you do not know.
    sentTo: list[Union[CollectionLinkChannel, str]]
    expiresAt: str  # ISO time the new link stops working


class MerchantWallet(TypedDict, total=False):
    id: str
    currencyCode: str
    balance: str
    balanceDisplay: DisplayMoney


class PaymentCheckoutResponse(TypedDict, total=False):
    processor: PaymentProcessor
    reference: str
    charge_currency: str
    charge_amount: float
    authorization_url: str
    checkout_url: str
    credit: MinorAmount | None  # what your wallet gets when the payment is made


class StoreProfile(TypedDict):
    id: str
    name: str
    tag: str


class AccountSummary(TypedDict, total=False):
    userId: str
    countryCode: str
    displayCurrency: str
    merchantWalletCurrencyCode: str
    storeProfile: StoreProfile | None


ExchangeRateResponse = TypedDict(
    "ExchangeRateResponse",
    {"from": str, "to": str, "rate": float, "isStale": NotRequired[bool]},
)

ConvertCurrencyResponse = TypedDict(
    "ConvertCurrencyResponse",
    {
        "from": str,
        "to": str,
        "amount": float,
        "convertedAmount": float,
        "rate": float,
    },
)


class PaginatedMeta(TypedDict):
    total: int
    page: int
    limit: int
    totalPages: int


class ListDeliveriesResponse(TypedDict):
    data: list[DeliveryListItem]
    meta: PaginatedMeta


# `currency`, `externalReference` and `merchantReference` can be `None`; no currency means US
# dollars.
class PaymentByExternalReferenceResponse(TypedDict, total=False):
    reference: str
    status: str
    amount: str
    currency: str
    externalReference: str
    merchantReference: str
    deliveryId: str | None
    trackingId: str | None
    createdAt: str
    updatedAt: str


class RefundProcessedData(TypedDict, total=False):
    deliveryId: str | None
    trackingId: str | None
    externalReference: str | None
    refundAmount: str | None
    refundSource: str | None
    refundKind: str | None
    reference: str | None
    processedAt: str


class WebhookEnvelope(TypedDict):
    event: WebhookEventName
    data: dict[str, object]


# ---------------------------------------------------------------- multi-stop: money

class MoneyWire(TypedDict):
    """Money as the API sends it: integer minor units in a string (may be negative in other contexts)."""

    amountMinor: str
    currency: str


class MoneyInput(TypedDict):
    """Money as the API accepts it (`payOnDelivery.amount`): non-negative minor units."""

    amountMinor: str
    currency: str


# ---------------------------------------------------------------- multi-stop: request types

ClientRef = str  # ^[A-Za-z0-9_-]{1,40}$, unique in the request
AddressPinSource = Literal["CONFIRMED_PIN", "GPS", "PLACE", "GEOCODE"]
UrgencyType = Literal["PRIORITY", "STANDARD", "SCHEDULED"]
FeePayer = Literal["CREATOR", "RECIPIENT", "SPLIT"]


class StopAddressInput(TypedDict, total=False):
    id: str  # a saved address of the account (uuid)
    address: str  # max 500
    floor: str  # max 100
    lat: float  # -90..90
    lon: float  # -180..180 (lon, not lng)
    googlePlaceId: str
    pinSource: AddressPinSource
    gpsAccuracyM: int  # 0..5000
    gpsFixAt: str  # ISO 8601
    landmark: Optional[str]  # max 120
    deliveryInstructions: Optional[str]  # max 500
    contactName: str  # max 120
    contactPhone: str  # international, "+234..."
    contactEmail: str
    additionalNote: str  # max 500


class StopContact(TypedDict, total=False):
    name: str  # max 120
    phone: str


class RecipientContact(TypedDict, total=False):
    name: str  # max 120
    phone: str
    shareTracking: bool  # default true


class PickupPackageInput(TypedDict):
    ref: ClientRef
    packageId: str  # uuid


class _PickupRequired(TypedDict):
    ref: ClientRef
    address: StopAddressInput
    packages: list[PickupPackageInput]  # 1..20


class PickupInput(_PickupRequired, total=False):
    contact: StopContact
    windowStart: str  # ISO 8601
    windowEnd: str


class DropoffPayOnDeliveryInput(TypedDict):
    amount: MoneyInput  # goods price only, in the quote currency
    remitTo: NotRequired[Literal["MY_WALLET", "COURIER_WALLET"]]  # default MY_WALLET


class DeliverySlotInput(TypedDict):
    date: str  # YYYY-MM-DD
    window: str  # "09:00 - 12:00"


class CourierAnyone(TypedDict):
    mode: Literal["ANYONE"]


class CourierSaved(TypedDict):
    mode: Literal["SAVED"]
    courierProfileIds: NotRequired[list[str]]  # 1..10 uuids


class CourierCompany(TypedDict):
    mode: Literal["COMPANY"]
    companyProfileId: str


class CourierSpecific(TypedDict):
    mode: Literal["SPECIFIC"]
    courierProfileId: str


CourierChoice = Union[CourierAnyone, CourierSaved, CourierCompany, CourierSpecific]


class _DropoffBase(TypedDict):
    address: StopAddressInput
    packageRefs: list[ClientRef]  # 1..20
    recipient: NotRequired[RecipientContact]
    payOnDelivery: NotRequired[DropoffPayOnDeliveryInput]
    windowStart: NotRequired[str]
    windowEnd: NotRequired[str]
    fleetTypeId: NotRequired[str]
    courier: NotRequired[CourierChoice]


class _TimingDefault(TypedDict):
    urgency: NotRequired[Literal["PRIORITY", "STANDARD"]]  # and no `slot`


class _TimingScheduled(TypedDict):
    urgency: Literal["SCHEDULED"]
    slot: DeliverySlotInput


class DropoffUnscheduled(_DropoffBase, _TimingDefault):
    pass


class DropoffScheduled(_DropoffBase, _TimingScheduled):
    pass


# SCHEDULED always with a slot; PRIORITY / STANDARD / no urgency never with one.
DropoffInput = Union[DropoffUnscheduled, DropoffScheduled]


class _StopsBase(TypedDict):
    pickups: list[PickupInput]  # 1..10
    dropoffs: list[DropoffInput]  # 1..20; pickups + dropoffs <= 21
    keepOrder: NotRequired[bool]
    fleetTypeId: NotRequired[str]
    timeZone: NotRequired[str]  # IANA, e.g. Africa/Lagos
    feePayer: NotRequired[FeePayer]
    courier: NotRequired[CourierChoice]


class DeliveryStopsUnscheduled(_StopsBase, _TimingDefault):
    pass


class DeliveryStopsScheduled(_StopsBase, _TimingScheduled):
    pass


# The body of the quote route, and the stops of a create that is not made from a quote.
DeliveryStopsRequest = Union[DeliveryStopsUnscheduled, DeliveryStopsScheduled]


class WalletPayment(TypedDict):
    method: Literal["WALLET"]
    walletCurrency: NotRequired[str]  # ^[A-Z]{3}$


class CheckoutPayment(TypedDict):
    method: Literal["CHECKOUT"]


class MultiStopCreateOptions(TypedDict, total=False):
    externalReference: str  # max 128, unique per account
    note: str  # max 128
    requireCollectionProofCode: bool  # default true
    requireDeliveryProofCode: bool  # default true; ignored when any drop has payOnDelivery
    notifyRecipients: bool  # default true


class _WalletFields(TypedDict):
    payment: WalletPayment  # WALLET may carry walletCurrency and never callbackUrl


class _CheckoutFields(TypedDict):
    payment: CheckoutPayment  # CHECKOUT never carries walletCurrency and may carry callbackUrl
    # Leave it out. Only pages of Waysdrop itself are accepted (400 otherwise).
    callbackUrl: NotRequired[str]


class _QuoteSource(TypedDict):
    quoteId: str


class _CreateFromQuoteWallet(_QuoteSource, _WalletFields, MultiStopCreateOptions):
    pass


class _CreateFromQuoteCheckout(_QuoteSource, _CheckoutFields, MultiStopCreateOptions):
    pass


class _CreateFromStopsUnscheduledWallet(DeliveryStopsUnscheduled, _WalletFields, MultiStopCreateOptions):
    pass


class _CreateFromStopsUnscheduledCheckout(DeliveryStopsUnscheduled, _CheckoutFields, MultiStopCreateOptions):
    pass


class _CreateFromStopsScheduledWallet(DeliveryStopsScheduled, _WalletFields, MultiStopCreateOptions):
    pass


class _CreateFromStopsScheduledCheckout(DeliveryStopsScheduled, _CheckoutFields, MultiStopCreateOptions):
    pass


# EITHER a quote OR the stops: beside `quoteId` none of pickups, dropoffs, keepOrder,
# fleetTypeId, urgency, slot, timeZone, feePayer or courier may be sent.
CreateFromQuote = Union[_CreateFromQuoteWallet, _CreateFromQuoteCheckout]
CreateFromStops = Union[
    _CreateFromStopsUnscheduledWallet,
    _CreateFromStopsUnscheduledCheckout,
    _CreateFromStopsScheduledWallet,
    _CreateFromStopsScheduledCheckout,
]
CreateMultiStopDelivery = Union[CreateFromQuote, CreateFromStops]


# ---------------------------------------------------------------- multi-stop: quote response

class QuoteStopAddress(TypedDict):
    # The quote uses `lng`; delivery reads use `lon`.
    addressLine1: str
    floor: NotRequired[str]
    lat: float
    lng: float
    landmark: NotRequired[str]


class _QuoteStopBase(TypedDict):
    ref: str  # "p0","p1",... (pickups[i]) or "d0","d1",... (dropoffs[i])
    position: int  # visiting order
    status: Literal["PENDING"]
    inputRef: NotRequired[str]
    address: QuoteStopAddress
    windowStart: NotRequired[str]
    windowEnd: NotRequired[str]
    serviceS: int
    packageIds: list[str]


class QuotePickupStop(_QuoteStopBase):
    kind: Literal["PICKUP"]


class QuoteDropoffStop(_QuoteStopBase):
    kind: Literal["DROPOFF"]
    pickupRefs: list[str]
    feeShare: MoneyWire


class QuoteReturnStop(_QuoteStopBase):
    kind: Literal["RETURN"]
    pickupRefs: list[str]


class QuoteOtherStop(_QuoteStopBase):
    """A kind this SDK does not know yet: the base fields are kept."""

    kind: str


QuoteStop = Union[QuotePickupStop, QuoteDropoffStop, QuoteReturnStop, QuoteOtherStop]


class QuoteLeg(TypedDict):
    seq: int
    fromRef: str
    toRef: str
    distanceM: int
    durationS: int
    source: str


class QuotePlan(TypedDict):
    version: int
    algorithm: str
    stops: list[QuoteStop]
    legs: list[QuoteLeg]
    totalDistanceM: int
    etaS: int
    degraded: bool
    optimizedSavingsM: NotRequired[int]


PriceLineCode = Union[
    Literal["DISTANCE", "EXTRA_STOPS", "WEIGHT", "SURCHARGE", "PROMO", "PACKAGE_HANDLING", "PRIORITY"], str
]


class PriceLine(TypedDict):
    code: PriceLineCode
    label: str
    amount: MoneyWire


class QuoteSlot(TypedDict):
    date: str
    window: str
    timeZone: NotRequired[str]


class StopShare(TypedDict):
    ref: str
    amount: MoneyWire


class QuoteCourier(TypedDict):
    matching: Union[Literal["ANYONE", "SPECIFIC", "MERCHANT_SPECIAL_COURIERS"], str]
    courierProfileIds: list[str]


class QuoteFeePayer(TypedDict):
    payer: FeePayer
    creatorDue: MoneyWire
    recipientDue: MoneyWire


class MultiStopQuote(TypedDict):
    quoteId: str
    expiresAt: str
    currency: str
    routeType: Union[RouteType, str]
    fleetTypeId: Optional[str]
    urgency: Optional[UrgencyType]  # None = STANDARD
    slot: Optional[QuoteSlot]
    plan: QuotePlan
    priceLines: list[PriceLine]
    total: MoneyWire
    perStopShare: list[StopShare]  # sums to total
    courier: QuoteCourier
    feePayer: QuoteFeePayer


# ---------------------------------------------------------------- multi-stop: delivery reads and the create result

DeliveryEngine = Literal["V2", "LEGACY"]
DropOutcome = Literal["ALL", "SOME", "NONE"]
#: Who brings a delivery: `data["object"]["method"]` of a `delivery.*` webhook. With
#: "store" the store brings the order itself: `courier` is None and `delivery.assigned` is
#: not sent. None is a store order not accepted yet, one the shopper collects, or one from
#: before this field.
DeliveryMethod = Union[Literal["courier", "warehouse", "store"], str]
DeliveryStopKind = Union[Literal["PICKUP", "DROPOFF", "RETURN", "HANDOVER"], str]
DeliveryStopStatus = Union[
    Literal["PENDING", "EN_ROUTE", "ARRIVED", "COMPLETED", "FAILED", "SKIPPED", "CANCELLED"], str
]
DeliveryStopFailedReason = Union[
    Literal["RECIPIENT_UNREACHABLE", "ADDRESS_NOT_FOUND", "RECIPIENT_REFUSED", "ACCESS_DENIED", "UNSAFE", "OTHER"],
    str,
]


class DeliveryStopAddress(TypedDict, total=False):
    """Every key is optional (`getDelivery` drops `city`; webhooks include it)."""

    id: str
    label: Optional[str]
    addressLine1: str
    addressLine2: Optional[str]
    floor: Optional[str]
    city: Optional[str]
    state: Optional[str]
    region: Optional[str]
    country: Optional[str]
    countryCode: Optional[str]
    zipCode: Optional[str]
    lat: Optional[float]
    lon: Optional[float]
    contactName: Optional[str]
    contactPhone: Optional[str]
    contactEmail: Optional[str]
    note: Optional[str]


class DeliveryStop(TypedDict):
    """One stop of a V2 delivery (also `data.object` of `delivery.stop.*` v2 webhooks)."""

    object: Literal["delivery_stop"]
    id: str
    deliveryId: str
    trackingId: Optional[str]
    sequence: int  # the stop number, NOT the visiting order (the array order is)
    kind: DeliveryStopKind
    status: DeliveryStopStatus
    address: Optional[DeliveryStopAddress]
    arrivedAt: Optional[str]
    completedAt: Optional[str]
    failedReason: Optional[DeliveryStopFailedReason]


class _ListP2PDelivery(TypedDict):
    id: str
    totalValue: str
    totalValueDisplay: DisplayMoney


class DeliveryListItem(TypedDict):
    """A row of `GET /api/deliveries`."""

    id: str
    trackingId: Optional[str]
    status: DeliveryStatus
    type: DeliveryType
    createdAt: str
    deliveryFee: str
    deliveryFeeDisplay: DisplayMoney
    p2pDelivery: Optional[_ListP2PDelivery]
    engine: DeliveryEngine
    stopCount: int


class WalletDebitFx(TypedDict):
    rateUsdToLocal: Optional[str]
    source: Optional[str]
    """Deprecated: Waysdrop's own name for where the rate came from. Still sent; don't use it."""
    capturedAt: Optional[str]


class WalletDebit(TypedDict):
    amount: MoneyWire
    covers: MoneyWire
    fx: WalletDebitFx


class HostedCheckoutSession(TypedDict, total=False):
    """All keys optional; snake_case exactly as the API sends them."""

    reference: str
    checkout_url: str
    authorization_url: str
    access_code: str
    processor: Union[Literal["PAYSTACK", "NOMBA", "STRIPE"], str]
    charge_currency: str
    charge_amount: float  # display only
    amount_usd: float


class _PackageValuePayment(TypedDict):
    amount: MoneyWire
    debits: list[WalletDebit]


class MultiStopPaymentPaid(TypedDict):
    """Every key but `status` is optional: a replay after 24 h returns only `status` (and `debits`)."""

    status: Literal["PAID"]
    reference: NotRequired[str]
    payer: NotRequired[FeePayer]
    due: NotRequired[MoneyWire]
    packageValue: NotRequired[_PackageValuePayment]
    debits: NotRequired[list[WalletDebit]]
    walletChannel: NotRequired[Literal["MERCHANT", "PRIMARY"]]


class MultiStopPaymentPending(TypedDict):
    status: Literal["PENDING"]
    reference: NotRequired[str]
    payer: NotRequired[FeePayer]
    due: NotRequired[MoneyWire]
    packageValue: NotRequired[_PackageValuePayment]
    checkoutUrl: NotRequired[Optional[str]]
    hostedCheckout: NotRequired[HostedCheckoutSession]


MultiStopPayment = Union[MultiStopPaymentPaid, MultiStopPaymentPending]


class RecipientPayment(TypedDict):
    status: Literal["PENDING", "PAID", "EXPIRED", "FAILED"]
    amount: MoneyWire
    checkoutUrl: Optional[str]


class MultiStopDeliveryV2Result(TypedDict):
    engine: Literal["V2"]
    delivery: DeliveryDetail
    payment: MultiStopPayment
    recipient: Optional[RecipientPayment]


class MultiStopDeliveryExistingResult(TypedDict):
    """`externalReference` matched a delivery you already made: nothing was charged."""

    engine: DeliveryEngine
    delivery: DeliveryDetail
    payment: None
    recipient: None


MultiStopDeliveryResult = Union[MultiStopDeliveryV2Result, MultiStopDeliveryExistingResult]


class UploadedImageError(TypedDict):
    error: str  # "UPLOAD_FAILED": this one was not saved, send it again


# One uploaded image: its address, or why it was not saved.
UploadedImage = Union[str, UploadedImageError]


class UploadImagesResponse(TypedDict):
    urls: list[UploadedImage]  # one entry per image, in the order you sent them
