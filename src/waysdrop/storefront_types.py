"""Types of the Storefront API (`client.storefront`, `/api/stores`, API 3.1.0).

Field for field the same as the Node SDK's `src/storefront.ts`.

- A field the API sends as `null` is `Optional[...]` (the key is always there).
- A response key added after a type was first published is `NotRequired`, so dicts you build
  yourself (test fakes) still type-check. The API sends it: its comment says when it is `None`.
- An optional request field is `NotRequired` and is left out of the JSON when unset: never send `None`.
- Money is `MoneyWire` (integer minor units in a string), never a float.
- Enums that come back from the server are open (`Union[Literal[...], str]`): an unknown value
  is still a valid response. Request enums are closed `Literal`s.
- Request shapes that name exactly one thing are unions of `TypedDict`s (one stock row identifier,
  one bag item shape, three delivery shapes, one sign-in contact), so a type checker refuses an
  invalid combination. The SDK does not re-validate them: the server answers `ONE_IDENTIFIER`
  or 400.
"""

from __future__ import annotations

import sys
from typing import Generic, Literal, Optional, TypeVar, Union

if sys.version_info >= (3, 11):
    from typing import NotRequired, TypedDict
else:
    from typing_extensions import NotRequired, TypedDict

from waysdrop.types import DeliveryStatus, MoneyWire

T = TypeVar("T")

# ---------------------------------------------------------------- paging


class StorefrontPageInfo(TypedDict):
    limit: int
    nextCursor: Optional[str]  # None on the last page


class StorefrontPage(TypedDict, Generic[T]):
    """One page of a list: pass `page["nextCursor"]` back as `cursor`."""

    items: list[T]
    page: StorefrontPageInfo


# ---------------------------------------------------------------- shared shapes


class StorefrontImageSize(TypedDict):
    width: int
    webp: str
    avif: str


class StorefrontImage(TypedDict):
    url: str
    width: Optional[int]
    height: Optional[int]
    sizes: list[StorefrontImageSize]


StorefrontWeekday = Union[
    Literal["SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"], str
]


class StorefrontOpeningDay(TypedDict):
    day: StorefrontWeekday
    opens: str  # "HH:mm"
    closes: str


class StorefrontHours(TypedDict):
    openNow: Optional[bool]
    takingOrders: bool
    opensAt: Optional[str]
    timezone: str
    openingHours: list[StorefrontOpeningDay]
    # During a holiday the store (or branch) planned, when it opens again; None otherwise.
    closedUntil: NotRequired[Optional[str]]


StorefrontReturnPayer = Union[Literal["STORE", "CUSTOMER", "SPLIT"], str]


class StorefrontSupport(TypedDict):
    email: Optional[str]
    phone: Optional[str]


class StorefrontStoreReturnPolicy(TypedDict):
    accepted: bool
    windowDays: Optional[int]
    note: Optional[str]
    paidBy: Optional[StorefrontReturnPayer]
    storeShareBps: Optional[int]


class StorefrontStore(StorefrontHours):
    """A store's profile (`GET /api/stores`, `GET /api/stores/{storeId}`)."""

    id: str
    name: Optional[str]
    tag: Optional[str]
    tagline: Optional[str]
    logo: Optional[StorefrontImage]
    description: Optional[str]
    currency: str
    support: StorefrontSupport
    returnPolicy: Optional[StorefrontStoreReturnPolicy]
    updatedAt: str


class StorefrontBranchAddress(TypedDict):
    line1: str
    line2: Optional[str]
    city: Optional[str]
    state: Optional[str]
    postalCode: Optional[str]
    country: str
    countryCode: Optional[str]


class StorefrontLatLng(TypedDict):
    lat: float
    lng: float  # the same as `lon`, under its first name
    lon: NotRequired[float]  # as in delivery addresses


class StorefrontBranch(StorefrontHours):
    """A place the store sells from. `main` is true for the store itself."""

    id: str
    name: Optional[str]
    main: bool
    address: Optional[StorefrontBranchAddress]
    location: Optional[StorefrontLatLng]
    pickup: bool
    updatedAt: str


StorefrontStockState = Union[Literal["IN_STOCK", "LOW_STOCK", "SOLD_OUT", "UNLIMITED"], str]


class StorefrontVariant(TypedDict):
    """One buyable variant. `id` is None for a product without variants."""

    id: Optional[str]
    sku: Optional[str]
    options: dict[str, str]
    image: Optional[StorefrontImage]
    price: MoneyWire
    compareAt: Optional[MoneyWire]
    offerEndsAt: Optional[str]
    currency: str
    available: Optional[int]
    stockState: StorefrontStockState


class StorefrontAttribute(TypedDict):
    key: str
    value: str


class StorefrontProductOption(TypedDict):
    name: str
    values: list[str]


class StorefrontProduct(TypedDict):
    id: str
    slug: str
    name: str
    sku: Optional[str]
    description: Optional[str]
    images: list[StorefrontImage]
    category: list[str]
    attributes: list[StorefrontAttribute]
    options: list[StorefrontProductOption]
    variants: list[StorefrontVariant]
    needsChoices: bool
    takesPriceOffers: bool  # a signed-in shopper can offer a lower price now (price_offers.make)
    weightGrams: int
    updatedAt: str
    # None when the store has not said.
    condition: NotRequired[Union[Literal["NEW", "USED"], str, None]]


# ---------------------------------------------------------------- offers

StorefrontOfferKind = Union[
    Literal["DISCOUNT", "BXGY", "QTY_TIERS", "SPEND_TIERS", "GIFT", "FREE_DELIVERY"], str
]


class StorefrontOfferBuyGet(TypedDict):
    buy: int
    get: int


class StorefrontOfferTier(TypedDict):
    minQuantity: Optional[int]
    minSpend: Optional[MoneyWire]
    percentOff: Optional[str]
    amountOff: Optional[MoneyWire]


class StorefrontOfferGift(TypedDict):
    productId: str
    name: str
    unitsLeft: Optional[int]


class StorefrontOfferProduct(TypedDict):
    id: str
    name: str


class StorefrontOffer(TypedDict):
    """A live offer that checkout applies by itself."""

    id: str
    title: str
    subtitle: str
    note: Optional[str]
    name: Optional[str]
    description: Optional[str]
    kind: StorefrontOfferKind
    appliesTo: Union[Literal["ITEMS", "DELIVERY_FEE", "SERVICE_FEE"], str]
    percentOff: Optional[str]
    amountOff: Optional[MoneyWire]
    maxDiscount: Optional[MoneyWire]
    buyGet: Optional[StorefrontOfferBuyGet]
    tiers: list[StorefrontOfferTier]
    gift: Optional[StorefrontOfferGift]
    minSpend: Optional[MoneyWire]
    maxSpend: Optional[MoneyWire]
    products: list[StorefrontOfferProduct]
    # Only EVERYONE and PAST_BUYERS (a delivered order from this store) are listed.
    audience: Union[Literal["EVERYONE", "PAST_BUYERS"], str]
    endsAt: Optional[str]


# ---------------------------------------------------------------- stock


class StorefrontBranchStock(TypedDict):
    """What a branch can sell now. `productId` and `variantId` are the store's own ids, None for
    an item only the branch sells (`variantId` also without variants)."""

    productId: Optional[str]
    variantId: Optional[str]
    # This branch's own ids. To sell from this branch, quote and order with `branchVariantId`,
    # or with `branchProductId` when that is None. The store's own ids sell from the main store.
    branchProductId: NotRequired[str]
    branchVariantId: NotRequired[Optional[str]]  # None for a product without variants
    sku: Optional[str]
    available: Optional[int]
    stockState: StorefrontStockState


class _StockRowCount(TypedDict):
    available: int  # a whole count, not a change
    # The `available` you last read, as listed (min(product, variant) for a variant capped by
    # its product): the row is set only if the listed figure is still that, read under the lock.
    expected: NotRequired[int]


class StorefrontStockRowBySku(_StockRowCount):
    sku: str


class StorefrontStockRowByVariant(_StockRowCount):
    variantId: str  # the store's or the branch's variant id


class StorefrontStockRowByProduct(_StockRowCount):
    productId: str  # a product without variants


# Exactly one identifier per row.
StorefrontStockRow = Union[StorefrontStockRowBySku, StorefrontStockRowByVariant, StorefrontStockRowByProduct]

StorefrontStockRowErrorCode = Union[
    Literal[
        "STOCK_CHANGED",
        "NOT_FOUND",
        "AMBIGUOUS_SKU",
        "VARIANT_REQUIRED",
        "DUPLICATE_ROW",
        "ONE_IDENTIFIER",
        "TRY_AGAIN",
        "REFUSED",
    ],
    str,
]


class StorefrontStockRowError(TypedDict):
    code: StorefrontStockRowErrorCode
    message: str


class StorefrontStockResult(TypedDict):
    index: int  # the row's place in your request
    status: Union[Literal["UPDATED", "UNCHANGED", "CONFLICT", "FAILED"], str]
    # The count now; on CONFLICT, the current listed `available`, read under the lock.
    available: Optional[int]
    error: Optional[StorefrontStockRowError]


class StorefrontStockPushResult(TypedDict):
    """The answer of `stock.set`: 200 even when rows fail, so read each row."""

    updated: int
    unchanged: int
    conflicts: int
    failed: int
    items: list[StorefrontStockResult]


# ---------------------------------------------------------------- product sync


class StorefrontSyncPrice(TypedDict):
    amountMinor: str  # a whole number above 0, as text
    currency: str


class _SyncVariantRequired(TypedDict):
    options: dict[str, str]


class StorefrontSyncVariant(_SyncVariantRequired, total=False):
    sku: str
    price: StorefrontSyncPrice
    image: str


class _SyncProductRequired(TypedDict):
    sku: str


class StorefrontSyncProduct(_SyncProductRequired, total=False):
    """One product of a sync, found by `sku`. A field left out keeps its value; a new product
    needs `name`, `price`, `images`, `category` and `weightGrams`."""

    name: str
    description: str
    price: StorefrontSyncPrice
    images: list[str]
    category: list[str]
    weightGrams: int
    attributes: list[StorefrontAttribute]
    options: list[StorefrontProductOption]
    variants: list[StorefrontSyncVariant]
    status: Literal["PUBLISHED", "UNPUBLISHED"]
    # Left out keeps it, None clears it.
    condition: NotRequired[Optional[Literal["NEW", "USED"]]]


class _SyncRequestRequired(TypedDict):
    products: list[StorefrontSyncProduct]


class StorefrontProductSyncRequest(_SyncRequestRequired, total=False):
    branchId: str


StorefrontSyncRowErrorCode = Union[
    Literal[
        "FIELDS_REQUIRED",
        "PRICE_REQUIRED",
        "PRICE_TOO_PRECISE",
        "CURRENCY_MISMATCH",
        "ATTRIBUTES_INVALID",
        "OPTIONS_AND_VARIANTS",
        "OPTION_TYPES_CHANGED",
        "VARIANT_OPTIONS",
        "VARIANT_SKU_REPEATED",
        "VARIANT_IMAGE",
        "IMAGE_HOST_NOT_ALLOWED",
        "IMAGE_REFUSED",
        "SKU_OF_DELETED_PRODUCT",
        "DUPLICATE_ROW",
        "TRY_AGAIN",
        "REFUSED",
    ],
    str,
]


class StorefrontSyncRowError(TypedDict):
    code: StorefrontSyncRowErrorCode
    message: str


class StorefrontSyncResult(TypedDict):
    index: int
    sku: str
    status: Union[Literal["CREATED", "UPDATED", "UNCHANGED", "FAILED"], str]
    productId: Optional[str]
    imagesPending: bool
    error: Optional[StorefrontSyncRowError]


class StorefrontProductSyncResult(TypedDict):
    """The answer of `catalogue.sync_products`: 200 even when rows fail."""

    created: int
    updated: int
    unchanged: int
    failed: int
    items: list[StorefrontSyncResult]


# ---------------------------------------------------------------- bag, delivery, quote


class StorefrontAddressInput(TypedDict, total=False):
    label: str
    address: str
    floor: str
    contactName: str
    contactPhone: str
    contactEmail: str
    additionalNote: str
    lat: float
    lon: float
    googlePlaceId: str
    pinSource: Literal["CONFIRMED_PIN", "GPS", "PLACE", "GEOCODE"]
    gpsAccuracyM: int
    gpsFixAt: str


class StorefrontBagItemOption(TypedDict):
    optionId: str
    itemIds: list[str]


class _BagItemBase(TypedDict):
    quantity: int
    options: NotRequired[list[StorefrontBagItemOption]]
    # Buy at the price agreed on this offer (`canOrder`). Needs the shopper token and the offer's own
    # variant, options and quantity. Never falls back to the full price.
    priceOfferId: NotRequired[str]


class StorefrontBagItemVariant(_BagItemBase):
    variantId: str
    productId: NotRequired[str]


class StorefrontBagItemProduct(_BagItemBase):
    productId: str  # a product without variants


# A variantId (with an optional productId), or a productId alone.
StorefrontBagItem = Union[StorefrontBagItemVariant, StorefrontBagItemProduct]

StorefrontSpeed = Union[Literal["PRIORITY", "STANDARD", "SCHEDULED"], str]


class StorefrontDeliveryNow(TypedDict):
    """DELIVERY with no date or slot."""

    method: Literal["DELIVERY"]
    address: NotRequired[StorefrontAddressInput]
    speed: NotRequired[Literal["PRIORITY", "STANDARD"]]
    notes: NotRequired[str]


class StorefrontDeliveryScheduled(TypedDict):
    """DELIVERY at a `date` ("YYYY-MM-DD") and `slot` ("10:00 - 12:00", at least an hour)."""

    method: Literal["DELIVERY"]
    address: NotRequired[StorefrontAddressInput]
    speed: NotRequired[Literal["SCHEDULED"]]
    date: str
    slot: str
    notes: NotRequired[str]


class StorefrontPickup(TypedDict):
    """PICKUP takes only a branch and notes."""

    method: Literal["PICKUP"]
    # Every item must be sold by it (`PICKUP_BRANCH_MISMATCH`): use the branch's own ids from
    # `stock.list`.
    branchId: NotRequired[str]
    notes: NotRequired[str]


StorefrontDelivery = Union[StorefrontDeliveryNow, StorefrontDeliveryScheduled, StorefrontPickup]


class _QuoteRequestRequired(TypedDict):
    items: list[StorefrontBagItem]


class StorefrontQuoteRequest(_QuoteRequestRequired, total=False):
    codes: list[str]
    delivery: StorefrontDelivery


StorefrontLineIssueCode = Union[
    Literal[
        "INSUFFICIENT_STOCK",
        "PRODUCT_UNAVAILABLE",
        "STORE_UNAVAILABLE",
        "DELIVERY_BLOCKED",
        "PICKUP_UNAVAILABLE",
        "INVALID_OPTIONS",
        "PRICE_OFFER_UNAVAILABLE",
    ],
    str,
]

# The store's price, a promotion (deal, offer or gift), or an agreed price offer.
StorefrontPriceSource = Union[Literal["LIST", "OFFER", "PRICE_OFFER"], str]

# Why a price offer cannot be used on a line.
StorefrontPriceOfferMissReason = Union[
    Literal["EXPIRED", "QUANTITY_CHANGED", "PRODUCT_CHANGED", "CURRENCY", "IN_USE"], str
]


class StorefrontBagLineIssue(TypedDict):
    code: StorefrontLineIssueCode
    message: str
    available: Optional[int]
    # On PRICE_OFFER_UNAVAILABLE, what is wrong with the price offer. None otherwise.
    reason: NotRequired[Optional[StorefrontPriceOfferMissReason]]


class StorefrontBagLine(TypedDict):
    item: Optional[int]  # the item's index in your request; None for a gift
    productId: str
    variantId: Optional[str]
    name: str
    quantity: int
    unitPrice: MoneyWire
    gross: MoneyWire
    discount: MoneyWire
    net: MoneyWire
    priceSource: StorefrontPriceSource
    priceOfferId: Optional[str]  # set only when priceSource is PRICE_OFFER
    giftOfferId: Optional[str]
    issue: Optional[StorefrontBagLineIssue]


class StorefrontPickupPlace(TypedDict):
    addressLine1: str
    area: Optional[str]
    landmark: Optional[str]
    countryCode: Optional[str]
    lat: Optional[float]
    lon: Optional[float]


StorefrontPodBlock = Union[
    Literal[
        "STORE_OFF",
        "PICKUP",
        "OVER_LIMIT",
        "UNDER_MINIMUM",
        "BUYER_BLOCKED",
        "NOTHING_TO_COLLECT",
        "PHONE_REQUIRED",
        "UNAVAILABLE",
    ],
    str,
]


class StorefrontShipmentOpening(TypedDict):
    isOpenNow: Optional[bool]
    opensAt: Optional[str]
    opensLabel: Optional[str]
    # During a holiday the seller planned, when it is back; it takes no orders until then.
    closedUntil: NotRequired[Optional[str]]
    closedUntilLabel: NotRequired[Optional[str]]  # the same in the seller's time, ready to show


class StorefrontShipmentPickup(TypedDict):
    available: bool
    location: Optional[StorefrontPickupPlace]


class StorefrontShipmentPayOnDelivery(TypedDict):
    available: bool
    reason: Optional[StorefrontPodBlock]
    collect: Optional[MoneyWire]


class StorefrontShipmentIssue(TypedDict):
    code: StorefrontLineIssueCode
    message: str


class StorefrontShipment(TypedDict):
    """The part of a bag one branch fulfils."""

    branchId: str
    name: str
    method: Union[Literal["DELIVERY", "PICKUP"], str]
    status: Union[Literal["PRICED", "NEEDS_ADDRESS", "BLOCKED"], str]
    fee: MoneyWire
    feeBeforeDiscount: MoneyWire
    serviceFee: MoneyWire
    total: MoneyWire
    distanceKm: Optional[float]
    etaSeconds: Optional[int]
    opening: StorefrontShipmentOpening
    pickup: StorefrontShipmentPickup
    payOnDelivery: StorefrontShipmentPayOnDelivery
    issues: list[StorefrontShipmentIssue]
    lines: list[StorefrontBagLine]


StorefrontCodeRefusal = Union[
    Literal[
        "UNKNOWN_CODE",
        "NOT_FOR_THESE_STORES",
        "NOT_FOR_THESE_ITEMS",
        "NOT_ELIGIBLE",
        "MISCONFIGURED",
        "ONE_PLATFORM_CODE",
        "ONE_STORE_CODE_PER_STORE",
        "USED_UP",
        "OWN_STORE",
        "STORE_FUNDED_ONLY",
        "NOT_APPLIED",
    ],
    str,
]


class StorefrontAppliedOffer(TypedDict):
    id: Optional[str]
    name: Optional[str]
    code: Optional[str]
    mechanic: StorefrontOfferKind  # the same as `kind`, under its first name
    saving: MoneyWire
    kind: NotRequired[StorefrontOfferKind]  # how it works, as in the list of offers


class StorefrontRefusedCode(TypedDict):
    code: str
    reasonCode: StorefrontCodeRefusal
    reason: str


class StorefrontOfferProgress(TypedDict):
    offerId: str
    mechanic: StorefrontOfferKind  # the same as `kind`, under its first name
    kind: NotRequired[StorefrontOfferKind]  # how it works, as in the list of offers
    text: str
    moreUnits: Optional[int]
    moreAmount: Optional[MoneyWire]
    progressBps: int


class StorefrontDeliveryChoice(TypedDict):
    speed: StorefrontSpeed
    available: bool
    needs: list[Union[Literal["date", "slot"], str]]
    fee: Optional[MoneyWire]
    total: Optional[MoneyWire]


class StorefrontQuoteTotals(TypedDict):
    items: MoneyWire
    discount: MoneyWire
    delivery: MoneyWire
    serviceFee: MoneyWire
    total: MoneyWire
    dueNow: MoneyWire
    dueOnDelivery: MoneyWire


class StorefrontBagQuote(TypedDict):
    """A priced bag. Send `expectedTotalMinor` and `currency` back when you create the order."""

    currency: str
    orderable: bool
    shipments: list[StorefrontShipment]
    offers: list[StorefrontAppliedOffer]
    refusedCodes: list[StorefrontRefusedCode]
    progress: list[StorefrontOfferProgress]
    deliveryChoices: list[StorefrontDeliveryChoice]
    totals: StorefrontQuoteTotals
    expectedTotalMinor: str


# ---------------------------------------------------------------- shoppers


class StorefrontPhoneContact(TypedDict):
    phone: str  # with the country code, e.g. +2348000000000


class StorefrontEmailContact(TypedDict):
    email: str


# Exactly one of phone and email.
StorefrontContact = Union[StorefrontPhoneContact, StorefrontEmailContact]


class StorefrontLoginCodeByPhone(StorefrontPhoneContact):
    shopperIp: NotRequired[str]


class StorefrontLoginCodeByEmail(StorefrontEmailContact):
    shopperIp: NotRequired[str]


StorefrontLoginCodeRequest = Union[StorefrontLoginCodeByPhone, StorefrontLoginCodeByEmail]


class StorefrontLoginCodeSent(TypedDict):
    loginId: str
    channel: Union[Literal["sms", "email"], str]
    expiresInSeconds: int


class StorefrontVerifyByPhone(StorefrontPhoneContact):
    loginId: str
    code: str  # the 6-digit code; on staging always "000000"


class StorefrontVerifyByEmail(StorefrontEmailContact):
    loginId: str
    code: str


StorefrontVerifyRequest = Union[StorefrontVerifyByPhone, StorefrontVerifyByEmail]


class StorefrontShopperSession(TypedDict):
    """Keep `shopperToken` on your server and pass it per call as `shopper_token`. It never
    changes."""

    shopperToken: str
    # When the token ends if it is not used again: 30 minutes after its last use. Every call
    # with the token moves it, never past `sessionEndsAt`.
    expiresAt: str
    canOrder: bool  # False for an email sign-in: it reads orders, but can't order or book a return
    # When it ends however much it is used: 2 hours after sign-in.
    sessionEndsAt: NotRequired[str]


class StorefrontSignedOut(TypedDict):
    """The answer of `shoppers.sign_out`: the token no longer works."""

    signedOut: Literal[True]


StorefrontOrderStatus = Union[
    Literal[
        "PENDING_PAYMENT", "PENDING", "CONFIRMED", "PROCESSING", "COMPLETED", "DECLINED", "CANCELLED"
    ],
    str,
]
StorefrontPaymentState = Union[
    Literal["PENDING", "PAID", "PAY_ON_DELIVERY", "NOT_PAID", "REFUNDING", "REFUNDED"], str
]


class StorefrontOrderSummary(TypedDict):
    orderId: str
    orderNumber: str
    branchId: str
    branchName: Optional[str]
    status: StorefrontOrderStatus
    method: Union[Literal["DELIVERY", "PICKUP"], str]
    placedAt: str
    total: MoneyWire
    payment: StorefrontPaymentState
    # Orders paid together share it, and the webhooks carry it. None on an old order.
    checkoutId: NotRequired[Optional[str]]
    # The `ref` your return page gets. Orders paid together share it. None on an old order.
    paymentReference: NotRequired[Optional[str]]


class StorefrontOrderListItem(StorefrontOrderSummary):
    """One order of `orders.list`."""

    # The last change to the order, its delivery or its refund: what `updated_since` asks.
    updatedAt: str


class StorefrontShopper(TypedDict):
    name: Optional[str]
    phone: Optional[str]  # masked
    email: Optional[str]
    canOrder: bool
    orders: StorefrontPage[StorefrontOrderSummary]
    # When the shopper token ends, as this call left it (see `StorefrontShopperSession`).
    expiresAt: NotRequired[str]
    sessionEndsAt: NotRequired[str]


# ---------------------------------------------------------------- orders


class _CreateOrderRequired(TypedDict):
    items: list[StorefrontBagItem]
    delivery: StorefrontDelivery
    expectedTotalMinor: str  # the quote's
    currency: str  # the quote's
    returnUrl: str
    cancelUrl: str


class StorefrontCreateOrderRequest(_CreateOrderRequired, total=False):
    codes: list[str]
    payOnDelivery: bool


class StorefrontPlacedOrder(TypedDict):
    orderId: str
    orderNumber: str
    branchId: str
    status: StorefrontOrderStatus
    total: MoneyWire


class StorefrontOrderPlaced(TypedDict):
    """Send the shopper to `paymentUrl` when it is set."""

    orders: list[StorefrontPlacedOrder]
    total: MoneyWire
    dueNow: MoneyWire
    dueOnDelivery: MoneyWire
    paymentUrl: Optional[str]
    cancelUrlUsed: Optional[bool]
    payBefore: Optional[str]
    # Save both. The payment these orders share: orders and webhooks carry it too.
    checkoutId: NotRequired[str]
    # The `ref` your return page gets: match the shopper who comes back with it.
    paymentReference: NotRequired[Optional[str]]


class StorefrontOrderItem(TypedDict):
    orderItemId: str
    productId: Optional[str]
    variantId: Optional[str]
    name: str
    quantity: int
    gift: bool
    priceSource: StorefrontPriceSource
    priceOfferId: Optional[str]
    total: Optional[MoneyWire]


class StorefrontOrderTotals(TypedDict):
    total: MoneyWire
    dueOnDelivery: MoneyWire


class StorefrontProofOfDelivery(TypedDict):
    step: Union[Literal["NOT_YET", "CODE_NEEDED", "DONE", "NOT_NEEDED"], str]
    completedAt: Optional[str]


class StorefrontOrderPickup(TypedDict):
    location: Optional[StorefrontPickupPlace]
    readyAt: Optional[str]
    collectBy: Optional[str]
    expired: bool


class StorefrontOrder(StorefrontOrderSummary):
    preparation: Optional[Union[Literal["PREPARING", "READY_FOR_PICKUP"], str]]
    deliveryStatus: Optional[DeliveryStatus]
    items: list[StorefrontOrderItem]
    totals: StorefrontOrderTotals
    paymentUrl: Optional[str]
    payBefore: Optional[str]
    trackingUrl: Optional[str]
    proofOfDelivery: StorefrontProofOfDelivery
    pickup: Optional[StorefrontOrderPickup]


# ---------------------------------------------------------------- returns

StorefrontReturnReason = Literal["WRONG_ITEM", "DAMAGED", "NOT_AS_DESCRIBED", "CHANGED_MIND", "OTHER"]
StorefrontReturnIneligibleReason = Union[
    Literal[
        "NO_RETURN_POLICY",
        "RETURNS_NOT_ACCEPTED",
        "NOT_DELIVERED",
        "WINDOW_CLOSED",
        "RETURN_EXISTS",
        "NOT_SUPPORTED",
        "NEEDS_SUPPORT",
    ],
    str,
]


class StorefrontReturnFee(TypedDict):
    total: MoneyWire
    storePays: MoneyWire
    shopperPays: MoneyWire


# DUE: on its way. DECLINED: no refund. NEEDS_SUPPORT: Waysdrop support is finishing it by hand,
# so it is not a "no".
StorefrontRefundStatus = Union[
    Literal["AWAITING_STORE", "DISPUTED", "DUE", "REFUNDED", "DECLINED", "NEEDS_SUPPORT"], str
]


class StorefrontReturnItem(TypedDict):
    orderItemId: str
    productId: Optional[str]
    name: str
    quantity: int


class StorefrontReturnReasonDetail(TypedDict):
    reason: Union[StorefrontReturnReason, str]
    note: Optional[str]
    storeFault: bool


class StorefrontRefundAmounts(TypedDict):
    items: MoneyWire
    cover: MoneyWire
    deducted: MoneyWire
    buyer: MoneyWire
    store: MoneyWire


class StorefrontRefund(TypedDict):
    status: StorefrontRefundStatus
    receivedAt: str
    storeDecideBy: str
    storeConfirmedAt: Optional[str]
    amounts: Optional[StorefrontRefundAmounts]
    settledAt: Optional[str]


class StorefrontActiveReturn(TypedDict):
    status: Union[
        Literal[
            "REQUEST_CREATED",
            "ASSIGNING",
            "PACKAGE_ASSIGNED",
            "PACKAGE_COLLECTED",
            "IN_TRANSIT",
            "DELIVERED",
            "PARTIALLY_DELIVERED",
            "RETURNED",
            "CANCELLED",
        ],
        str,
    ]
    fee: StorefrontReturnFee
    returnReason: Optional[StorefrontReturnReasonDetail]
    refund: Optional[StorefrontRefund]


class StorefrontReturn(TypedDict):
    """An order's return state. `reason` says why it is not `eligible`."""

    orderId: str
    eligible: bool
    reason: Optional[StorefrontReturnIneligibleReason]
    returnBy: Optional[str]
    items: list[StorefrontReturnItem]
    reasons: list[Union[StorefrontReturnReason, str]]
    activeReturn: Optional[StorefrontActiveReturn]


class StorefrontReturnQuoteItem(TypedDict):
    orderItemId: str
    quantity: int


class _ReturnQuoteRequired(TypedDict):
    items: list[StorefrontReturnQuoteItem]
    reason: StorefrontReturnReason


class StorefrontReturnQuoteRequest(_ReturnQuoteRequired, total=False):
    note: str


class StorefrontReturnQuote(TypedDict):
    quoteId: str
    expiresAt: str
    fee: StorefrontReturnFee
    bookable: bool


class StorefrontReturnBookRequest(TypedDict):
    quoteId: str
    reason: StorefrontReturnReason


# ---------------------------------------------------------------- price offers

# Open: the first three. Treat an unknown value as ended.
StorefrontPriceOfferStatus = Union[
    Literal[
        "AWAITING_STORE",
        "AWAITING_CUSTOMER",
        "ACCEPTED",
        "USED",
        "LAPSED",
        "DECLINED",
        "WITHDRAWN",
        "EXPIRED",
        "CANCELLED",
    ],
    str,
]

StorefrontPriceOfferAction = Union[Literal["ACCEPT", "COUNTER", "DECLINE", "WITHDRAW"], str]


class StorefrontPriceOfferWindows(TypedDict):
    """How long each side has to answer, and how long an agreed price is held."""

    storeReplyHours: int
    customerReplyHours: int
    holdHours: int


class StorefrontPriceOfferTries(TypedDict):
    left: int
    max: int


# `from` is a Python keyword, so it needs the functional form.
_TriesFrom = TypedDict("_TriesFrom", {"from": Optional[str]})


class StorefrontPriceOfferTriesLeft(StorefrontPriceOfferTries, _TriesFrom):
    """Offers left today on a product; `from` is when the next opens, with none left."""


class StorefrontPriceOfferBounds(TypedDict):
    productId: str
    variantId: Optional[str]
    quantity: int
    listUnitPrice: MoneyWire
    minUnitPrice: MoneyWire  # Waysdrop's rule for every store, never the store's own lowest price
    maxUnitPrice: MoneyWire
    step: MoneyWire
    triesLeft: StorefrontPriceOfferTriesLeft
    windows: StorefrontPriceOfferWindows


class _MakePriceOfferBase(TypedDict):
    quantity: int
    unitPriceMinor: str  # the price for ONE, in minor units of the listed price's currency
    options: NotRequired[list[StorefrontBagItemOption]]


class StorefrontMakePriceOfferVariant(_MakePriceOfferBase):
    variantId: str
    productId: NotRequired[str]


class StorefrontMakePriceOfferProduct(_MakePriceOfferBase):
    productId: str  # a product without variants


StorefrontMakePriceOfferRequest = Union[StorefrontMakePriceOfferVariant, StorefrontMakePriceOfferProduct]

StorefrontPriceOfferDeclineReason = Literal["PRICE_TOO_HIGH", "OTHER"]


class StorefrontPriceOfferRange(TypedDict):
    min: MoneyWire
    max: MoneyWire


class _TryAgainBase(TypedDict):
    allowed: bool
    reason: Optional[str]
    left: int


class StorefrontPriceOfferTryAgain(_TryAgainBase, _TriesFrom):
    """Whether the shopper can make another offer on the item, and `from` when."""


class StorefrontPriceOfferStep(TypedDict):
    by: Union[Literal["SHOPPER", "STORE", "SYSTEM"], str]
    action: str
    unitPrice: Optional[MoneyWire]
    at: str


class StorefrontPriceOffer(TypedDict):
    """A price negotiated for one item: for exactly this variant, options and quantity."""

    id: str
    status: StorefrontPriceOfferStatus
    branchId: str  # the store or branch that sells the item
    productId: str
    variantId: Optional[str]
    name: str
    image: Optional[str]
    variantNames: list[str]
    options: list[StorefrontBagItemOption]
    quantity: int
    listUnitPrice: MoneyWire
    shopperLastPrice: Optional[MoneyWire]
    storeLastPrice: Optional[MoneyWire]
    agreedUnitPrice: Optional[MoneyWire]
    replyBy: Optional[str]  # whoever's turn it is answers before this
    holdUntil: Optional[str]  # the agreed price can be bought until this
    windows: StorefrontPriceOfferWindows
    declineReason: Optional[str]
    counterRange: Optional[StorefrontPriceOfferRange]
    actions: list[StorefrontPriceOfferAction]
    canOrder: bool  # send priceOfferId with the item to buy at the agreed price
    orderId: Optional[str]  # the unpaid order holding the price; cancelled, the price is free again
    tryAgain: Optional[StorefrontPriceOfferTryAgain]
    history: list[StorefrontPriceOfferStep]
    createdAt: str


# ---------------------------------------------------------------- webhooks (v2)

StorefrontWebhookEventType = Literal[
    "product.updated",
    "product.deleted",
    "inventory.updated",
    "offer.updated",
    "store.updated",
    "price_offer.updated",
]


class _ProductEventObjectBase(TypedDict):
    object: Literal["product"]
    id: str
    storeId: str
    slug: Optional[str]  # slug, sku and name are None if the product never was on sale
    sku: Optional[str]
    name: Optional[str]
    updatedAt: str


class StorefrontProductUpdatedObject(_ProductEventObjectBase):
    status: Literal["PUBLISHED", "UNPUBLISHED"]


class StorefrontProductDeletedObject(_ProductEventObjectBase):
    status: Literal["DELETED"]


# The product as it last was on sale (either status).
StorefrontProductEventObject = Union[StorefrontProductUpdatedObject, StorefrontProductDeletedObject]


class StorefrontInventoryEventObject(TypedDict):
    object: Literal["inventory"]
    id: str  # "<branchId>:<item id>": NOT a UUID, never parse it as one
    storeId: str
    branchId: str
    productId: Optional[str]
    variantId: Optional[str]
    sku: Optional[str]
    available: Optional[int]
    stockState: StorefrontStockState
    updatedAt: str


class StorefrontOfferEventObject(TypedDict):
    object: Literal["offer"]
    id: str
    storeId: str
    title: Optional[str]
    live: bool
    endsAt: Optional[str]
    updatedAt: str


StorefrontReloadList = Literal["products", "inventory", "offers"]


class StorefrontStoreEventObject(TypedDict):
    object: Literal["store"]
    id: str
    name: Optional[str]
    reload: list[StorefrontReloadList]  # read every list named here again
    updatedAt: str


class StorefrontPriceOfferEventObject(TypedDict):
    """A price offer after one change. It never says who the shopper is."""

    object: Literal["price_offer"]
    id: str
    storeId: str
    productId: str
    variantId: Optional[str]
    quantity: int
    status: StorefrontPriceOfferStatus
    turn: Optional[Literal["SHOPPER", "STORE"]]  # who answers next
    listUnitPrice: MoneyWire
    lastUnitPrice: MoneyWire  # the last price for one that either side named
    agreedUnitPrice: Optional[MoneyWire]
    replyBy: Optional[str]
    holdUntil: Optional[str]
    updatedAt: str


class _EventEnvelopeAccount(TypedDict):
    id: str


class _EventBase(TypedDict):
    id: str
    apiVersion: str
    createdAt: str
    livemode: bool
    account: _EventEnvelopeAccount
    sequence: int


class _ProductUpdatedData(TypedDict):
    object: StorefrontProductUpdatedObject


class _ProductDeletedData(TypedDict):
    object: StorefrontProductDeletedObject


class _InventoryData(TypedDict):
    object: StorefrontInventoryEventObject


class _OfferData(TypedDict):
    object: StorefrontOfferEventObject


class _StoreData(TypedDict):
    object: StorefrontStoreEventObject


class _PriceOfferData(TypedDict):
    object: StorefrontPriceOfferEventObject


class StorefrontProductUpdatedEvent(_EventBase):
    type: Literal["product.updated"]
    data: _ProductUpdatedData


class StorefrontProductDeletedEvent(_EventBase):
    type: Literal["product.deleted"]
    data: _ProductDeletedData


class StorefrontInventoryUpdatedEvent(_EventBase):
    type: Literal["inventory.updated"]
    data: _InventoryData


class StorefrontOfferUpdatedEvent(_EventBase):
    type: Literal["offer.updated"]
    data: _OfferData


class StorefrontStoreUpdatedEvent(_EventBase):
    type: Literal["store.updated"]
    data: _StoreData


class StorefrontPriceOfferUpdatedEvent(_EventBase):
    type: Literal["price_offer.updated"]
    data: _PriceOfferData


# The v2 envelope, keyed by `type`.
StorefrontWebhookEvent = Union[
    StorefrontProductUpdatedEvent,
    StorefrontProductDeletedEvent,
    StorefrontInventoryUpdatedEvent,
    StorefrontOfferUpdatedEvent,
    StorefrontStoreUpdatedEvent,
    StorefrontPriceOfferUpdatedEvent,
]
