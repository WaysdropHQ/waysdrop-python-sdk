# Made by contract/generate.py from the API contract. Do not edit: run `python contract/generate.py`.
# fmt: off
"""Every type, error code and event of the Courier API, with the contract's own words."""

import sys
from typing import Any, Dict, Final, List, Literal, NamedTuple, Optional, Tuple, Union

from waysdrop.courier.files import CourierFile

if sys.version_info >= (3, 11):
    from typing import NotRequired, TypedDict
else:
    from typing_extensions import NotRequired, TypedDict


__all__ = [
    "AcceptJobRequest",
    "AcceptJobResult",
    "AddVehicleRequest",
    "Area",
    "ArriveAtStopRequest",
    "AssignJobRequest",
    "COURIER_ERRORS",
    "COURIER_EVENT_TYPES",
    "Collect",
    "CollectStatus",
    "CompleteStopRequest",
    "CourierAccount",
    "CourierAccountCompany",
    "CourierAccountKey",
    "CourierAccountLimits",
    "CourierErrorCode",
    "CourierErrorInfo",
    "CourierEvent",
    "CourierEventAccount",
    "CourierEventType",
    "CourierScope",
    "CreatePracticeJobRequest",
    "DeclineJobRequest",
    "DeclineJobResult",
    "DeclineReason",
    "FailStopRequest",
    "FieldError",
    "Goods",
    "InvitationNotice",
    "InviteRiderRequest",
    "InvitedRider",
    "Job",
    "JobAction",
    "JobAssignedEvent",
    "JobAssignedEventData",
    "JobAssignedEventObject",
    "JobCancelledEvent",
    "JobCancelledEventData",
    "JobCancelledEventObject",
    "JobChangedEvent",
    "JobChangedEventData",
    "JobChangedEventObject",
    "JobChangedEventObjectStop",
    "JobCompletedEvent",
    "JobCompletedEventData",
    "JobCompletedEventObject",
    "JobCompletedEventObjectStop",
    "JobOffer",
    "JobOrRequest",
    "JobPage",
    "JobProgress",
    "JobRequest",
    "JobRequestClosedEvent",
    "JobRequestClosedEventData",
    "JobRequestClosedEventObject",
    "JobRequestPage",
    "JobRequestStop",
    "JobRequestedEvent",
    "JobRequestedEventData",
    "JobRequestedEventObject",
    "JobRequestedEventObjectOffer",
    "JobStatus",
    "JobStop",
    "JobUnassignedEvent",
    "JobUnassignedEventData",
    "JobUnassignedEventObject",
    "MoneyWire",
    "PageInfo",
    "PhotoFallback",
    "PhotoFallbackReason",
    "PickupCode",
    "PickupTiming",
    "PingEvent",
    "PingEventData",
    "PingEventObject",
    "PlayPracticeEventRequest",
    "PracticeEvent",
    "PracticeEventList",
    "PracticeHelp",
    "PracticeScenario",
    "Proof",
    "RemovedRider",
    "RemovedVehicle",
    "Rider",
    "RiderIneligibleReason",
    "RiderLocation",
    "RiderLocationEntry",
    "RiderLocationsRequest",
    "RiderLocationsResult",
    "RiderLocationsResultResult",
    "RiderPage",
    "RiderStatus",
    "RiderUpdatedEvent",
    "RiderUpdatedEventData",
    "RiderUpdatedEventObject",
    "StartStopRequest",
    "StopAction",
    "StopActionResult",
    "StopCustomer",
    "StopFailReason",
    "StopFailRefusal",
    "StopKind",
    "StopPackage",
    "StopProgress",
    "StopStatus",
    "TotalWeight",
    "TripPayReview",
    "TripPayReviewStatus",
    "UpdateRiderRequest",
    "UpdateVehicleRequest",
    "UploadProofRequest",
    "UploadVehiclePhotoRequest",
    "Vehicle",
    "VehicleApproval",
    "VehiclePage",
    "VehiclePaper",
    "VehiclePhoto",
    "VehicleStatus",
    "VehicleType",
    "VehicleTypeList",
    "VehicleUpdatedEvent",
    "VehicleUpdatedEventData",
    "VehicleUpdatedEventObject",
    "WaitingForPayment",
]


CourierErrorCode = Literal["ALREADY_ASSIGNED", "API_KEY_EXPIRED", "API_KEY_INVALID", "API_KEY_IN_URL", "API_KEY_IP_NOT_ALLOWED", "API_KEY_MALFORMED", "API_KEY_MISSING", "API_KEY_REVOKED", "API_KEY_SCOPE_REQUIRED", "API_KEY_WRONG_ENVIRONMENT", "API_KEY_WRONG_HEADER", "API_KEY_WRONG_TYPE", "CODE_INVALID", "CODE_LOCKED", "CODE_UNAVAILABLE", "COLLECTION_CONFIRM_REQUIRED", "COMPANY_NOT_ACTIVE", "IDEMPOTENCY_KEY_INVALID", "IDEMPOTENCY_KEY_REQUIRED", "IDEMPOTENCY_KEY_REUSED", "IDEMPOTENCY_REQUEST_IN_PROGRESS", "IDEMPOTENCY_RESPONSE_UNAVAILABLE", "INTERNAL_ERROR", "INVALID_CURSOR", "JOB_ALREADY_COLLECTED", "JOB_NOT_ACTIVE", "JOB_NOT_FOUND", "JOB_RIDER_CHANGED", "OFFER_NOT_FOUND", "ON_SORTING_ROUTE", "POD_UNPAID", "PRACTICE_EVENT_NOT_POSSIBLE", "PROOF_LIMIT_REACHED", "PROOF_NOT_FOUND", "QR_NOT_COLLECTABLE", "RATE_LIMITED", "RIDER_ALREADY_ON_TEAM", "RIDER_CONTACT_REQUIRED", "RIDER_HAS_ACTIVE_JOB", "RIDER_IS_OWNER", "RIDER_NOT_ELIGIBLE", "RIDER_NOT_FOUND", "SECRET_KEY_IN_BROWSER", "SERVICE_BUSY", "STOPS_INVALID_INPUT", "STOP_NOT_FOUND", "STOP_OUT_OF_ORDER", "STOP_TRANSITION_CONFLICT", "TEST_KEY_REQUIRED", "TOO_FAR_FROM_STOP", "TRANSFER_IN_PROGRESS", "UPLOAD_HEIC_UNSUPPORTED", "UPLOAD_NOT_AN_IMAGE", "UPLOAD_TOO_LARGE", "VALIDATION_FAILED", "VEHICLE_ALREADY_EXISTS", "VEHICLE_NOT_FOUND", "VEHICLE_ON_ACTIVE_JOB", "VEHICLE_PHOTO_NOT_FOUND", "VEHICLE_TYPE_NOT_FOUND"]
"""An error code this version of the SDK knows. New ones can appear."""


class CourierErrorInfo(NamedTuple):
    """What one error code means."""

    status: int
    """The HTTP status it comes with."""
    meaning: str
    what_to_do: str


COURIER_ERRORS: Final[Dict[CourierErrorCode, CourierErrorInfo]] = {
    "ALREADY_ASSIGNED": CourierErrorInfo(409, "Someone else was first.", "Drop the request. With `details.reason`: `PAYMENT_PENDING` means another courier accepted and the customer is paying, so it may open again; `UNPAID` means the request changed, so read it again. Null: it is gone."),
    "API_KEY_EXPIRED": CourierErrorInfo(401, "The key is past its end date.", "Make a new one."),
    "API_KEY_INVALID": CourierErrorInfo(401, "We do not know this key.", "Check it, or make a new one."),
    "API_KEY_IN_URL": CourierErrorInfo(401, "The key was in the web address, where servers and browsers save it.", "Replace the key, then send the new one in the header."),
    "API_KEY_IP_NOT_ALLOWED": CourierErrorInfo(403, "The call came from an address that is not on the key's list.", "The owner adds the address, or removes the list."),
    "API_KEY_MALFORMED": CourierErrorInfo(401, "This is not a whole key: cut short, or with a space in it.", "Copy it again. `details` has both lengths."),
    "API_KEY_MISSING": CourierErrorInfo(401, "No key was sent.", "Send it in the `api-key` header."),
    "API_KEY_REVOKED": CourierErrorInfo(401, "The key was switched off for good.", "Make a new one."),
    "API_KEY_SCOPE_REQUIRED": CourierErrorInfo(403, "The key lacks the permission named in `x-scope`.", "Ask the owner to add `details.scope` to the key on the courier website, under API."),
    "API_KEY_WRONG_ENVIRONMENT": CourierErrorInfo(401, "The key was made for another Waysdrop system.", "Check the address and the key."),
    "API_KEY_WRONG_HEADER": CourierErrorInfo(401, "The key was sent in `Authorization`.", "Move it to the `api-key` header."),
    "API_KEY_WRONG_TYPE": CourierErrorInfo(401, "This is a merchant key (`wsp_`).", "Make a courier key on the courier website."),
    "CODE_INVALID": CourierErrorInfo(422, "The code is missing or wrong.", "Ask the receiver again. `details.attemptsLeft` tries are left (null when no code was sent)."),
    "CODE_LOCKED": CourierErrorInfo(423, "Too many wrong codes for this stop.", "Wait `details.retryAfterSeconds` seconds, then ask the receiver for their newest code."),
    "CODE_UNAVAILABLE": CourierErrorInfo(409, "The receiver had no working code, so a new one was just sent.", "Ask the receiver for the new code and send it. Don't send the same code again."),
    "COLLECTION_CONFIRM_REQUIRED": CourierErrorInfo(409, "This pickup is finished by the sender confirming the rider's code, not by this call.", "Show the code from `getPickupCode`, or send `photoFallback` if nobody can confirm."),
    "COMPANY_NOT_ACTIVE": CourierErrorInfo(403, "The company is paused, suspended, closed or, for a live key, no longer verified.", "The owner must contact Waysdrop support."),
    "IDEMPOTENCY_KEY_INVALID": CourierErrorInfo(400, "The `Idempotency-Key` has a wrong format.", "Use 1 to 255 letters, digits, `_`, `.`, `:` or `-`. A UUID is best."),
    "IDEMPOTENCY_KEY_REQUIRED": CourierErrorInfo(400, "The `Idempotency-Key` header is missing.", "Add it, with a new value for each action."),
    "IDEMPOTENCY_KEY_REUSED": CourierErrorInfo(409, "This key was used for a different request.", "Use a new key for a new action."),
    "IDEMPOTENCY_REQUEST_IN_PROGRESS": CourierErrorInfo(409, "The first call with this key is still running.", "Wait for `Retry-After`, then send the same request with the same key."),
    "IDEMPOTENCY_RESPONSE_UNAVAILABLE": CourierErrorInfo(409, "The action was done, but its answer was not kept.", "Read the job, rider or vehicle. Do not send the action again."),
    "INTERNAL_ERROR": CourierErrorInfo(500, "Something broke on our side.", "Try again with the same `Idempotency-Key`, more slowly each time. If it stays, send us the `correlationId`."),
    "INVALID_CURSOR": CourierErrorInfo(400, "The `cursor` is not one we gave for this list.", "Start again without a cursor."),
    "JOB_ALREADY_COLLECTED": CourierErrorInfo(409, "A package was already collected.", "The riders hand the job over in the Waysdrop app."),
    "JOB_NOT_ACTIVE": CourierErrorInfo(409, "The job is over.", "Nothing to do."),
    "JOB_NOT_FOUND": CourierErrorInfo(404, "No request or job of yours has this id.", "Check the id. The request may have ended, or the job may have left your company."),
    "JOB_RIDER_CHANGED": CourierErrorInfo(409, "Another rider has the job now.", "Read the job, then decide again. `details.riderId` has it now."),
    "OFFER_NOT_FOUND": CourierErrorInfo(404, "This rider has no open offer on the job.", "Read the request again: another rider may have one. `details.reason` can be `COURIER_BUSY` (has a job) or `COURIER_UNAVAILABLE` (cannot take jobs now)."),
    "ON_SORTING_ROUTE": CourierErrorInfo(409, "The job goes through a sorting centre.", "Run it in the Waysdrop app."),
    "POD_UNPAID": CourierErrorInfo(409, "The receiver has not paid yet.", "Ask them to pay with their own link. Try again when `collect.status` is `PAID`."),
    "PRACTICE_EVENT_NOT_POSSIBLE": CourierErrorInfo(409, "This cannot happen to the practice job in its current state.", "Read the job, then choose an event that fits."),
    "PROOF_LIMIT_REACHED": CourierErrorInfo(409, "This stop already has 5 unused proofs.", "Use the ones you have, or wait until they expire."),
    "PROOF_NOT_FOUND": CourierErrorInfo(404, "A proof is unknown, used, older than 24 hours, or for another stop or rider.", "Upload it again with `uploadProof`."),
    "QR_NOT_COLLECTABLE": CourierErrorInfo(409, "There is no code to show now.", "See `details.reason`: `NOT_ARRIVED` (arrive first), `NOT_READY` (wait), `ALREADY_COLLECTED` or `FINISHED` (read the job), `NO_PROOF_NEEDED` (call `completeStop`)."),
    "RATE_LIMITED": CourierErrorInfo(429, "Too many calls. `details.limit` names the limit.", "Wait `Retry-After` seconds, then double the wait each time it happens again."),
    "RIDER_ALREADY_ON_TEAM": CourierErrorInfo(409, "This rider is already on your team.", "Find them with `listRiders`."),
    "RIDER_CONTACT_REQUIRED": CourierErrorInfo(400, "No `phone` or `email` was sent.", "Send at least one."),
    "RIDER_HAS_ACTIVE_JOB": CourierErrorInfo(409, "The rider has a job.", "Finish it, or move it with `assignJob`, then try again."),
    "RIDER_IS_OWNER": CourierErrorInfo(409, "This is the company owner.", "The owner cannot be invited, changed or removed."),
    "RIDER_NOT_ELIGIBLE": CourierErrorInfo(422, "This rider cannot take the job or vehicle.", "See `details.reason` (`RiderIneligibleReason`) and fix it, or choose another rider."),
    "RIDER_NOT_FOUND": CourierErrorInfo(404, "No rider of yours has this id.", "Use an `id` from `listRiders`. An invited rider has none until they accept."),
    "SECRET_KEY_IN_BROWSER": CourierErrorInfo(403, "The call came from a web page, where anyone can copy the key.", "Call from your server, and replace this key."),
    "SERVICE_BUSY": CourierErrorInfo(503, "We cannot take this call right now. Reads often still work; in maintenance nothing does.", "Wait `Retry-After` seconds, then send the same request again (with the same `Idempotency-Key`, on the calls that take one). Nothing was done."),
    "STOPS_INVALID_INPUT": CourierErrorInfo(400, "A value cannot be used here, for example an old `location.capturedAt`, or a `code` at a pickup.", "Fix the field in `details.field`."),
    "STOP_NOT_FOUND": CourierErrorInfo(404, "No such stop, or this rider does not have its job.", "Read the job: check `riderId` and the stop ids."),
    "STOP_OUT_OF_ORDER": CourierErrorInfo(409, "Another stop comes first.", "Work on the job's `nextStopId`."),
    "STOP_TRANSITION_CONFLICT": CourierErrorInfo(409, "The stop cannot do this in its current state.", "Read the job and look at the `actions` of the stop. `details.refusal`, `details.canFailAt` or `details.graceEndsAt` can say more."),
    "TEST_KEY_REQUIRED": CourierErrorInfo(403, "Practice calls need a test key.", "Use a key that starts with `wsc_test_`."),
    "TOO_FAR_FROM_STOP": CourierErrorInfo(422, "The rider is not at the stop, as far as we can tell.", "Send a fresh location when they are within 300 m. `details.reason`: `TOO_FAR` (`details.distanceM` says how far), or `NOT_USED` (we could not trust this location)."),
    "TRANSFER_IN_PROGRESS": CourierErrorInfo(409, "The riders are handing the job over in the app.", "Wait until they finish or cancel it."),
    "UPLOAD_HEIC_UNSUPPORTED": CourierErrorInfo(415, "HEIC photos are not accepted.", "Convert the photo to JPG and send it again."),
    "UPLOAD_NOT_AN_IMAGE": CourierErrorInfo(415, "The file is not a JPG, PNG, WebP or AVIF image.", "Send a different file."),
    "UPLOAD_TOO_LARGE": CourierErrorInfo(413, "The file is over 9 MB.", "Make it smaller and send it again."),
    "VALIDATION_FAILED": CourierErrorInfo(400, "The request has a missing, wrong or unknown field.", "Fix each field listed in `details.errors`."),
    "VEHICLE_ALREADY_EXISTS": CourierErrorInfo(409, "A vehicle with this registration number or VIN is already on Waysdrop.", "Look for it with `listVehicles`. If it is not yours, contact support."),
    "VEHICLE_NOT_FOUND": CourierErrorInfo(404, "No vehicle of yours has this id.", "Use an `id` from `listVehicles`."),
    "VEHICLE_ON_ACTIVE_JOB": CourierErrorInfo(409, "The vehicle is on a job.", "Try again when the job is over, or move the job first."),
    "VEHICLE_PHOTO_NOT_FOUND": CourierErrorInfo(422, "`imageUrl` is not an address we gave you.", "Upload the photo with `uploadVehiclePhoto` and use its `imageUrl`."),
    "VEHICLE_TYPE_NOT_FOUND": CourierErrorInfo(404, "Unknown `typeId`.", "Take one from `listVehicleTypes`."),
}
"""Every error code of the Courier API: its HTTP status, what it means and what to do. A newer API can send a code that is not here: go by `status_code` then."""


CourierScope = Literal["jobs:read", "jobs:respond", "jobs:run", "riders:manage", "vehicles:manage", "location:write"]
"""What a courier key may do. The owner ticks these when making the key.

- `jobs:read`: read requests and jobs
- `jobs:respond`: accept, decline and choose the rider
- `jobs:run`: run stops, pickup codes and proofs
- `riders:manage`: read, invite, change and remove riders
- `vehicles:manage`: read, add, change and remove vehicles
- `location:write`: send riders' positions
"""


JobStatus = Literal["ASSIGNING", "PACKAGE_ASSIGNED", "PACKAGE_COLLECTED", "IN_TRANSIT", "DELIVERED", "PARTIALLY_DELIVERED", "RETURNED", "CANCELLED"]
"""Where a job is. New values can appear: treat an unknown one as running and read the job again later.

- `ASSIGNING`: looking for a courier. Only on a `job_request`. Next: `PACKAGE_ASSIGNED`. Do: accept or decline
- `PACKAGE_ASSIGNED`: your rider has it, nothing collected yet. Next: `PACKAGE_COLLECTED` or `CANCELLED`. Do: go to the pickup. The only state in which `assign_job` works
- `PACKAGE_COLLECTED`: the rider has the goods. Next: `IN_TRANSIT` or a final state. Do: go to the next stop
- `IN_TRANSIT`: on the way to, at, or between drop-offs. Next: a final state. Do: run the stop in `nextStopId`
- `DELIVERED`: final. Everything was delivered
- `PARTIALLY_DELIVERED`: final. Some drop-offs were delivered, others were not
- `RETURNED`: final. Nothing was delivered and everything went back to the sender
- `CANCELLED`: final. The job was cancelled. Do: tell the rider to stop
"""


StopKind = Literal["PICKUP", "DROPOFF", "RETURN", "HANDOVER"]
"""What happens at a stop.

- `PICKUP`: the rider collects packages
- `DROPOFF`: the rider delivers packages
- `RETURN`: packages go back to the sender. Added when a drop-off fails
- `HANDOVER`: packages change rider at a sorting centre. Only in the app
"""


StopStatus = Literal["PENDING", "EN_ROUTE", "ARRIVED", "COMPLETED", "FAILED", "SKIPPED", "CANCELLED"]
"""Where a stop is.

- `PENDING`: not started; an earlier stop comes first. Next: `EN_ROUTE`, `SKIPPED` or `CANCELLED`. Do: wait
- `EN_ROUTE`: the rider is on the way. Set by Waysdrop when the job is accepted or the stop before it ends. Next: `ARRIVED`, `COMPLETED`, `FAILED`, `SKIPPED` or `CANCELLED`. Do: call `arrive_at_stop` when there
- `ARRIVED`: the rider is there. Next: `COMPLETED` or `FAILED`. Do: finish it
- `COMPLETED`: final. Done
- `FAILED`: final. It could not be done; `failedReason` says why
- `SKIPPED`: final. Not visited, because its packages were never collected
- `CANCELLED`: final. Removed with the job or by the sender
"""


InvitationNotice = Literal["EMAIL", "NO_EMAIL", "PHONE_ONLY"]
"""Whether we tell a rider about your invitation. It never tells whether the phone or email has a Waysdrop account.

- `EMAIL`: we are emailing them
- `NO_EMAIL`: no email this time, for example when they had one today. Do: tell them yourself
- `PHONE_ONLY`: we do not text phone numbers. Do: tell them yourself
"""


RiderStatus = Literal["PENDING", "ACTIVE", "DECLINED", "EXPIRED", "DETACHED"]
"""Where a rider is with your company.

- `PENDING`: invited, not answered. Next: `ACTIVE`, `DECLINED` or `EXPIRED`. Do: ask them to open the app
- `ACTIVE`: on your team; can get jobs. Next: `DETACHED`
- `DECLINED`: said no. Final. Do: invite again if you agree with them
- `EXPIRED`: 7 days passed, or you withdrew it or invited them again. Final. Do: invite again
- `DETACHED`: left or was removed. Final
"""


VehicleStatus = Literal["AVAILABLE", "UNAVAILABLE", "IN_REPAIR", "FAULTY"]
"""Whether the vehicle can work. You set it.

- `AVAILABLE`: can work. The only one that gets jobs
- `UNAVAILABLE`: not in use
- `IN_REPAIR`: being repaired
- `FAULTY`: broken
"""


VehicleApproval = Literal["VERIFIED", "UNVERIFIED"]
"""Whether Waysdrop allows the vehicle. You can't set it. A vehicle you add is `VERIFIED` at once, and changing it does not alter this.

- `VERIFIED`: allowed; it can get jobs
- `UNVERIFIED`: Waysdrop staff blocked it. It gets no new jobs until they allow it again. Do: contact support
"""


JobAction = Literal["ACCEPT", "DECLINE", "ASSIGN"]
"""A call you can make now.

- `ACCEPT`: `accept_job`
- `DECLINE`: `decline_job`
- `ASSIGN`: `assign_job`
"""


StopAction = Literal["START", "ARRIVE", "GET_PICKUP_CODE", "COMPLETE", "FAIL"]
"""A call you can make now for this stop, for the rider who has the job. An empty list means nothing to do here yet, or ever.

- `START`: `start_stop`
- `ARRIVE`: `arrive_at_stop`
- `GET_PICKUP_CODE`: `get_pickup_code`
- `COMPLETE`: `complete_stop`
- `FAIL`: `fail_stop`
"""


DeclineReason = Literal["PRICE_TOO_LOW", "TOO_FAR", "NOT_AVAILABLE", "CANT_CARRY", "OTHER"]
"""Why your riders decline.

- `PRICE_TOO_LOW`: the pay is too low
- `TOO_FAR`: the pickup or route is too far
- `NOT_AVAILABLE`: not free now
- `CANT_CARRY`: the goods do not suit the vehicle
- `OTHER`: something else; add a `note`
"""


StopFailReason = Literal["RECIPIENT_UNREACHABLE", "ADDRESS_NOT_FOUND", "RECIPIENT_REFUSED", "ACCESS_DENIED", "UNSAFE", "OTHER"]
"""Why a stop could not be done.

- `RECIPIENT_UNREACHABLE`: nobody answers at the stop
- `ADDRESS_NOT_FOUND`: the place cannot be found
- `RECIPIENT_REFUSED`: they refuse to hand over or take the goods
- `ACCESS_DENIED`: the rider cannot get in
- `UNSAFE`: the place is not safe
- `OTHER`: something else; add a `note`
"""


StopFailRefusal = Literal["NOT_ARRIVED", "REPORTED_TOO_FAR", "NO_LIVE_LOCATION", "STALE_LIVE_LOCATION", "MOCK_LOCATION", "LOW_ACCURACY", "LIVE_TOO_FAR", "WAIT_LONGER"]
"""Why a drop-off cannot be failed yet (`details.refusal`).

- `NOT_ARRIVED`: arrive first
- `REPORTED_TOO_FAR`: the location you sent is not at the stop
- `NO_LIVE_LOCATION`: we have no position of the rider: send the location again
- `STALE_LIVE_LOCATION`: our last position is over 2 minutes old: send a new one
- `MOCK_LOCATION`: the position is marked as simulated
- `LOW_ACCURACY`: the position is not exact enough (over 100 m)
- `LIVE_TOO_FAR`: our last position is not at the stop
- `WAIT_LONGER`: wait until `details.canFailAt`
"""


PhotoFallbackReason = Literal["NO_PHONE_OR_INTERNET", "LINK_NOT_RECEIVED", "CODE_NOT_ACCEPTED", "NOBODY_ABLE_TO_CONFIRM", "OTHER"]
"""Why nobody could confirm the rider's pickup code.

- `NO_PHONE_OR_INTERNET`: the sender has no phone or internet
- `LINK_NOT_RECEIVED`: their link did not arrive
- `CODE_NOT_ACCEPTED`: the code was refused
- `NOBODY_ABLE_TO_CONFIRM`: nobody there may confirm
- `OTHER`: something else; `note` is then required
"""


RiderIneligibleReason = Literal["COURIER_BUSY", "PROFILE_NOT_ACTIVE", "ACCOUNT_NOT_IN_GOOD_STANDING", "MATCHING_OFF", "NO_ELIGIBLE_VEHICLE", "PAPERS_EXPIRED", "MISSING_PACKAGE_TYPES", "PAY_ON_DELIVERY_OFF", "NO_LOCATION", "LOCATION_STALE", "SENDER_OR_THEIR_ORG", "TOO_MANY_UNPAID", "PERMISSION_OFF", "OWNS_VEHICLE"]
"""Why a rider cannot take the job or vehicle.

- `COURIER_BUSY`: has a job already
- `PROFILE_NOT_ACTIVE`: their account is not active
- `ACCOUNT_NOT_IN_GOOD_STANDING`: they or the company are suspended or not verified
- `MATCHING_OFF`: they switched job requests off in the app
- `NO_ELIGIBLE_VEHICLE`: no vehicle that is `AVAILABLE`, not blocked, and of a type the job allows
- `PAPERS_EXPIRED`: a vehicle paper is past its date
- `MISSING_PACKAGE_TYPES`: they do not carry this kind of goods
- `PAY_ON_DELIVERY_OFF`: they cannot take pay-on-delivery jobs
- `NO_LOCATION`: no position yet: call `send_rider_locations`
- `LOCATION_STALE`: their last position is over 24 hours old
- `SENDER_OR_THEIR_ORG`: they are the sender or work for them
- `TOO_MANY_UNPAID`: they accepted as many jobs as allowed that the customers have not paid yet
- `PERMISSION_OFF`: the owner switched this work off for them in Waysdrop
- `OWNS_VEHICLE`: they own a vehicle, so you cannot give them one
"""


CollectStatus = Literal["NOT_OPEN", "AWAITING_PAYMENT", "PAID", "LOCKED", "CLOSED", "REFUNDED"]
"""Where the payment of a pay-on-delivery drop-off is.

- `NOT_OPEN`: the goods are not collected yet
- `AWAITING_PAYMENT`: the receiver can pay now
- `PAID`: paid. The stop can be completed
- `LOCKED`: Waysdrop support is looking at it
- `CLOSED`: ended unpaid
- `REFUNDED`: paid back
"""


class FieldError(TypedDict):
    """One bad field."""

    field: str
    """Which one, with dots for nesting."""
    message: str
    """What is wrong with it."""


class MoneyWire(TypedDict):
    """An exact amount. Read it with a decimal or big-integer type, never a float. `150000` in NGN is 1,500.00 naira."""

    amountMinor: str
    """Whole minor units (kobo, cents), as a string."""
    currency: str
    """ISO 4217 code. It decides how many minor units make one: 100 for NGN and USD, 1 for JPY."""


class PageInfo(TypedDict):
    """Where you are in a list."""

    limit: int
    """The page size used."""
    nextCursor: Optional[str]
    """Send it as `cursor` for the next page. Null on the last page."""


class CourierAccountCompany(TypedDict):
    """Your company."""

    id: str
    """The company."""
    name: str
    """Its name on Waysdrop."""


class CourierAccountKey(TypedDict):
    """The key you called with. Never the secret itself."""

    name: str
    """The name the owner gave it."""
    hint: str
    """Its start and end, to tell keys apart."""
    mode: Union[Literal["test", "live"], str]
    """`test`: practice jobs only. `live`: real jobs."""
    scopes: List[Union[CourierScope, str]]
    """What it may do."""
    expiresAt: Optional[str]
    """When it stops working. Null: never."""


class CourierAccountLimits(TypedDict):
    """The limits in force now. See "Limits" at the top."""

    requestsPerMinute: int
    """Calls with this key."""
    companyRequestsPerMinute: int
    """Calls with all keys of the company in this mode."""
    positionsPerMinute: int
    """Riders' positions, all keys together."""
    locationsPerCall: int
    """Riders in one `send_rider_locations` call."""
    riderInvitesPerDay: int
    """Invitations."""
    newVehiclesPerDay: int
    """Vehicles added."""
    jobDetailReadsPerDay: int
    """`get_job` answers with customer details."""
    practiceJobsPerDay: int
    """Practice jobs. Test keys only."""


class CourierAccount(TypedDict):
    """The company, this key and the limits."""

    company: CourierAccountCompany
    """Your company."""
    key: CourierAccountKey
    """The key you called with. Never the secret itself."""
    livemode: bool
    """False with a test key, true with a live one."""
    liveAccess: Union[Literal["NOT_REQUESTED", "REQUESTED", "APPROVED"], str]
    """`NOT_REQUESTED`: the owner has not asked for live access, or Waysdrop said no (the courier website shows why, and the owner can ask again). `REQUESTED`: Waysdrop is checking the company. `APPROVED`: the owner can make live keys.

    There are no other values. A company that is paused, suspended, switched off or closed gets 403 `COMPANY_NOT_ACTIVE` on every call, this one included, with test and live keys. An approved company that is no longer verified gets the same 403 with a live key, while a test key still answers `APPROVED`.
    """
    limits: CourierAccountLimits
    """The limits in force now. See "Limits" at the top."""


class Area(TypedDict):
    """Roughly where a stop is."""

    city: Optional[str]
    """City or local area. Null when unknown."""
    state: Optional[str]
    """State or region. Null when unknown."""
    countryCode: str
    """ISO 3166 two letters."""


class StopCustomer(TypedDict):
    """The exact place and who to ask for. Personal data: show it to the rider and delete it when the job is over."""

    addressLine1: str
    """Street address."""
    floor: Optional[str]
    """Floor or unit. Null when not given."""
    landmark: Optional[str]
    """Something near it. Null when not given."""
    lat: Optional[float]
    """Latitude of the pin. Null when there is no good pin: use the address."""
    lon: Optional[float]
    """Longitude of the pin. Null together with `lat`."""
    contactName: Optional[str]
    """Who to ask for. Null when not given."""
    contactPhone: Optional[str]
    """Their phone, with country code. Null when not given."""
    instructions: Optional[str]
    """Their note for the rider. Null when not given."""


class TotalWeight(TypedDict):
    """All packages together."""

    kg: str
    """Kilograms, as a decimal string."""
    quantity: int
    """How many pieces."""


class Goods(TypedDict):
    """What is carried, without anything the sender typed."""

    totalWeight: Optional[TotalWeight]
    """Null when unknown."""
    packageTypes: List[str]
    """Names of the package types."""
    handling: List[Union[Literal["FRAGILE", "KEEP_UPRIGHT", "NO_STACKING", "KEEP_DRY", "KEEP_FLAT", "PERISHABLE", "TEMPERATURE_CONTROLLED", "LIQUID"], str]]
    """How to handle them. Empty: nothing special."""
    deliverWithinMinutes: Optional[int]
    """For goods that spoil: deliver within this time after pickup. Null: no limit."""
    highValue: bool
    """Worth a lot. The value itself is never shown."""
    checkRecipientId: bool
    """The rider must check the receiver's ID."""


PickupTiming = TypedDict(
    "PickupTiming",
    {
        # `PRIORITY`: as fast as possible. `STANDARD`: now. `SCHEDULED`: in the window below.
        "urgency": Union[Literal["PRIORITY", "STANDARD", "SCHEDULED"], str],
        # Start of the window. Null unless `SCHEDULED`.
        "from": Optional[str],
        # End of the window. Null unless `SCHEDULED`.
        "to": Optional[str],
        # Time zone of the pickup, for showing the window. Null unless `SCHEDULED`.
        "timeZone": Optional[str],
    },
)
"""When to collect."""


class JobOffer(TypedDict):
    """One of your riders who can take this request."""

    riderId: str
    """Send it to `accept_job` or `decline_job`."""
    riderName: Optional[str]
    """Their name, so your dispatcher can choose. Null when unknown."""
    expiresAt: str
    """Answer before this. It can move later; the offer ends sooner only if the job is taken or cancelled."""
    distanceToPickupKm: Optional[int]
    """About how far the rider is from the pickup, in a straight line, in whole kilometres. Null when unknown."""
    nextJob: bool
    """True: they are on a job now, and this one would follow it."""


class JobRequestStop(TypedDict):
    """One stop of a request. Area only."""

    id: str
    """The stop. It keeps this id after you accept."""
    kind: Union[StopKind, str]
    """What happens there."""
    position: Optional[int]
    """Its place in the route, from 1."""
    area: Area
    """Roughly where."""
    windowStart: Optional[str]
    """Do not come before this. Null: any time."""
    windowEnd: Optional[str]
    """Do not come after this. Null: any time."""


class WaitingForPayment(TypedDict):
    """An accepted request that the customer still has to pay."""

    riderId: str
    """Your rider who accepted."""
    payBy: str
    """The customer has until then. It can move a little later."""


class RiderLocation(TypedDict):
    """Where the rider is, as their phone measured it."""

    lat: float
    """Latitude."""
    lon: float
    """Longitude."""
    accuracyM: NotRequired[float]
    """How exact it is, in metres, as the phone says. Left out: unknown, and no accuracy is counted in your favour."""
    capturedAt: NotRequired[str]
    """When the phone measured it. At most 2 minutes ago in a stop call, 60 seconds in `send_rider_locations`, and never in the future. Left out: now."""
    mocked: NotRequired[bool]
    """True when the phone says the position is simulated. Always pass it on when you know it. Left out: false."""


class PracticeHelp(TypedDict):
    """What a real person would know. Only on practice jobs."""

    dropoffCode: str
    """The receiver's code: send it to `complete_stop`."""
    wrongCode: str
    """Send this one to see `CODE_INVALID`, and five times to see `CODE_LOCKED`."""
    standHere: RiderLocation
    """Send this as `location` to be at the stop in `nextStopId`."""
    standTooFar: RiderLocation
    """Send this one to see `TOO_FAR_FROM_STOP`."""


class JobRequest(TypedDict):
    """A job your riders can take. Nothing about the customer is in it: accept first."""

    object: Literal["job_request"]
    """Always `job_request`."""
    id: str
    """The job. It keeps this id after you accept."""
    livemode: bool
    """True: a real job. False: a practice job."""
    status: Union[JobStatus, str]
    """Always `ASSIGNING`."""
    actions: List[Union[JobAction, str]]
    """What you can do now."""
    offers: List[JobOffer]
    """Your riders who can take it, first deadline first. At least one."""
    pay: MoneyWire
    """What your company gets, after Waysdrop's commission."""
    customerPaysAfterAccept: bool
    """True: accepting agrees the price, and the job is yours only once the customer has paid."""
    waitingForPayment: Optional[WaitingForPayment]
    """A rider of yours accepted and the customer has not paid yet. Null: nobody of yours is waiting."""
    payOnDelivery: bool
    """True: a receiver pays for the goods on their own phone before you hand them over."""
    isReturn: bool
    """True: a buyer sends an order back to a store."""
    timing: PickupTiming
    """When to collect."""
    vehicleType: Optional[str]
    """The vehicle the customer asked for. Null: any."""
    goods: Goods
    """What is carried."""
    stops: List[JobRequestStop]
    """The route, in visiting order."""
    distanceKm: Optional[int]
    """Length of the whole route, in whole kilometres. Null when unknown."""
    createdAt: str
    """When it was booked."""
    practice: NotRequired[PracticeHelp]
    """Only on practice jobs. Live jobs do not have this field."""


class Collect(TypedDict):
    """Pay on delivery at this drop-off. The receiver pays Waysdrop on their own phone. The rider never takes money."""

    amount: MoneyWire
    """What the receiver pays."""
    status: Union[CollectStatus, str]
    """Complete the stop only when `PAID`."""


class StopPackage(TypedDict):
    """A package at a stop."""

    id: str
    """The package. The same id at its pickup and its drop-off."""
    name: Optional[str]
    """What the sender called it. Null unless `customerDetails` is `VISIBLE`."""
    description: Optional[str]
    """More about it. Null when not given, or unless `customerDetails` is `VISIBLE`."""
    quantity: int
    """How many pieces."""
    packageType: str
    """Its type."""


TripPayReviewStatus = Literal["UNDER_REVIEW", "APPROVED", "REJECTED"]
"""Where the check of the trip pay is.

- `UNDER_REVIEW`: staff are checking it; nothing is paid yet. Next: `APPROVED` or `REJECTED`. Do: nothing, wait for `job.changed`
- `APPROVED`: final. It is paid to your company: at once, or, for a drop-off approved while the job still runs, with the job's `pay`
- `REJECTED`: final. It is not paid. Contact support if you have a question
"""


class TripPayReview(TypedDict):
    """The check of the pay for a failed pickup or drop-off."""

    status: Union[TripPayReviewStatus, str]
    """Where the check is."""
    amount: MoneyWire
    """What your company gets if it is approved, after commission."""


class JobStop(TypedDict):
    """One stop of a job."""

    id: str
    """The stop. Use it in the stop calls."""
    kind: Union[StopKind, str]
    """What happens there."""
    status: Union[StopStatus, str]
    """Where it is now."""
    position: Optional[int]
    """Its place in the route, from 1. Null when it is skipped or cancelled."""
    actions: List[Union[StopAction, str]]
    """What you can do now. Empty: nothing."""
    codeRequired: bool
    """True: a code finishes this stop. At a `PICKUP` the rider shows it (`get_pickup_code`). At a `DROPOFF` or `RETURN` the receiver reads theirs out and you send it (`complete_stop`)."""
    area: Area
    """Roughly where."""
    customer: Optional[StopCustomer]
    """The exact place and contact. Null unless `customerDetails` is `VISIBLE`."""
    packages: List[StopPackage]
    """What to collect or hand over here."""
    collect: Optional[Collect]
    """Pay on delivery here. Null: nothing to collect."""
    windowStart: Optional[str]
    """Do not come before this. Null: any time."""
    windowEnd: Optional[str]
    """Do not come after this. Null: any time."""
    arrivedAt: Optional[str]
    """When the rider arrived. Null until then."""
    completedAt: Optional[str]
    """When it was finished. Null until then."""
    failedReason: Optional[Union[StopFailReason, str]]
    """Why it failed. Null unless it failed, or while `graceEndsAt` runs."""
    tripPay: Optional[MoneyWire]
    """What the trip to this failed stop earns, after commission. For a drop-off it is the way there and the way back, and it is set only if staff checked it: else that pay is just part of the job's `pay`. Null when it earns nothing, while staff check it, and when they reject it."""
    tripPayReview: Optional[TripPayReview]
    """Set when Waysdrop staff check that pay first. It stays here after the job is over. Until they approve, the job's `pay` leaves it out. Null: no check."""
    graceEndsAt: Optional[str]
    """A failure was reported, and counts from this time. Until then the stop can still be completed. Null: none reported."""


class Job(TypedDict):
    """A job of your company. The same shape in the list and in `get_job`; only `get_job` fills in the customer's details."""

    object: Literal["job"]
    """Always `job`."""
    id: str
    """The job."""
    livemode: bool
    """True: a real job. False: a practice job."""
    status: Union[JobStatus, str]
    """Where it is now."""
    riderId: Optional[str]
    """The rider who has it. Send this id in every stop call. Null while the job rests at a sorting centre, between two riders."""
    actions: List[Union[JobAction, str]]
    """What you can do with the job now. `ASSIGN` only before collection."""
    nextStopId: Optional[str]
    """The stop to work on now. Null when the job is over."""
    appOnly: Optional[Union[Literal["SORTING_ROUTE"], str]]
    """Null: run it here or in the app. `SORTING_ROUTE`: it goes through a sorting centre, so run it in the app; stop calls answer 409 `ON_SORTING_ROUTE`."""
    customerDetails: Union[Literal["VISIBLE", "NOT_INCLUDED", "HIDDEN"], str]
    """`VISIBLE`: `customer` and package names are filled in. `NOT_INCLUDED`: this is a list; call `get_job` for them. `HIDDEN`: the job is over, so nobody gets them any more."""
    pay: MoneyWire
    """What your company gets, after Waysdrop's commission. It can change when stops change. On a `CANCELLED` job it is the pay that was agreed, not money you got: the stop's `tripPay` says what a trip to a failed stop earned."""
    isReturn: bool
    """True: a buyer sends an order back to a store."""
    timing: PickupTiming
    """When to collect."""
    goods: Optional[Goods]
    """What is carried. Null when the job is over."""
    stops: List[JobStop]
    """The route, in visiting order. Stops that are skipped or cancelled come last."""
    createdAt: str
    """When it was booked."""
    updatedAt: str
    """The last change to the job or a stop."""
    practice: NotRequired[PracticeHelp]
    """Only on practice jobs. Live jobs do not have this field."""


JobOrRequest = Union[JobRequest, Job]
"""Look at `object`: `job_request` or `job`."""


class StopProgress(TypedDict):
    """Where a stop is."""

    id: str
    """The stop."""
    kind: Union[StopKind, str]
    """What happens there."""
    status: Union[StopStatus, str]
    """Where it is now."""
    actions: List[Union[StopAction, str]]
    """What you can do now. Empty: nothing."""


class JobProgress(TypedDict):
    """The answer of every write on a job: ids, states and what you can do next. Never customer details; call `get_job` for those."""

    jobId: str
    """The job."""
    status: Union[JobStatus, str]
    """Where the job is now."""
    riderId: Optional[str]
    """The rider who has it. Null while it is a request, or while the job rests at a sorting centre, between two riders."""
    actions: List[Union[JobAction, str]]
    """What you can do with the job now."""
    nextStopId: Optional[str]
    """The stop to work on now. Null when the job is over, or not yours yet."""
    stops: List[StopProgress]
    """The route, in visiting order."""


PracticeScenario = Literal["simple", "three_drops", "pay_on_delivery", "price_offer", "return"]
"""A kind of practice job.

- `simple`: one pickup, one drop-off
- `three_drops`: one pickup, three drop-offs
- `pay_on_delivery`: the receiver pays before you hand over
- `price_offer`: the customer pays only after you accept, so `accept_job` answers `PENDING_PAYMENT`
- `return`: nobody can take the drop-off. Arrive and call `fail_stop`, then take the goods back
"""


class CreatePracticeJobRequest(TypedDict):
    """Which kind."""

    scenario: PracticeScenario
    """What happens in it."""


PracticeEvent = Literal["sender_confirms_pickup", "receiver_pays", "customer_pays", "customer_misses_payment", "customer_changes_address", "customer_cancels", "another_courier_accepts", "request_expires"]
"""What the other side does.

- `sender_confirms_pickup`: the sender confirms the rider's code, once the rider has arrived
- `receiver_pays`: the receiver pays, in a `pay_on_delivery` job, once the goods are collected. No webhook: `collect.status` on the job turns `PAID`
- `customer_pays`: the customer pays, in a `price_offer` job you accepted. The job is then yours, unless that rider has another running job by now
- `customer_misses_payment`: the customer does not pay in time. The request opens again (`job.changed` with `PAYMENT_MISSED`), but the rider who accepted can't accept it again, as in a real job. The second time the job is cancelled (`job.request_closed`). When none of your other riders can take it, `job.request_closed` comes when the request ends: wait, or play `request_expires` or `another_courier_accepts`
- `customer_changes_address`: a drop-off the rider has not arrived at yet moves, on a job you have
- `customer_cancels`: the customer cancels. On a request you get `job.request_closed`; on your job `job.cancelled`, and only until the goods are collected
- `another_courier_accepts`: someone else takes the request. Not while the customer is paying
- `request_expires`: nobody answered in time. Not while the customer is paying
"""


class PlayPracticeEventRequest(TypedDict):
    """What should happen."""

    event: PracticeEvent
    """Who does what."""


class CourierEventAccount(TypedDict):
    """The Waysdrop account your webhook address belongs to."""

    id: str


class JobRequestedEventObjectOffer(TypedDict):
    riderId: str
    """A rider who can take it."""
    expiresAt: str
    """Answer before this."""


class JobRequestedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    status: Literal["ASSIGNING"]
    offers: List[JobRequestedEventObjectOffer]
    """The riders of the company who can take it now. A newer job.requested for the same job replaces this list."""
    expiresAt: str
    """The last of these deadlines."""
    updatedAt: str
    """When this happened."""


class JobRequestedEventData(TypedDict):
    object: JobRequestedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobRequestedEvent(TypedDict):
    """`job.requested`: Your riders can take a job.

    Sent when: an offer reaches a rider of the company. One event per company and job, not per rider. It is sent again when a new round of offers starts after the request closed: treat the newest one as current.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.requested"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobRequestedEventData


class JobRequestClosedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    closeReason: Union[Literal["TAKEN", "EXPIRED", "DECLINED", "CLOSED"], str]
    """TAKEN: another company or rider has it. EXPIRED: nobody answered in time; sent when the next round of offers starts, not at the exact minute. DECLINED: your riders declined. CLOSED: it was cancelled, or changed so that your riders cannot take it."""
    updatedAt: str
    """When this happened."""


class JobRequestClosedEventData(TypedDict):
    object: JobRequestClosedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobRequestClosedEvent(TypedDict):
    """`job.request_closed`: None of your riders can take the job any more.

    Sent when: the company's last open offer on the job ends without the job becoming its own. A request that simply ran out is announced when the next round of offers starts, not at the exact minute: go by `expiresAt`.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.request_closed"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobRequestClosedEventData


class JobAssignedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    status: Union[Literal["PACKAGE_ASSIGNED", "PACKAGE_COLLECTED", "IN_TRANSIT"], str]
    """Where the job is now."""
    riderId: str
    """The rider who has the job."""
    previousRiderId: Optional[str]
    """The rider of yours who had it before. Null: it is new to your company."""
    updatedAt: str
    """When this happened."""


class JobAssignedEventData(TypedDict):
    object: JobAssignedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobAssignedEvent(TypedDict):
    """`job.assigned`: A rider of yours has the job.

    Sent when: a rider of the company accepts, or the job moves to another of its riders, through the API or the app.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.assigned"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobAssignedEventData


class JobUnassignedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    previousRiderId: str
    """The rider of yours who had it."""
    reason: Union[Literal["HANDED_OVER", "OTHER"], str]
    """HANDED_OVER: given to a rider outside your company. OTHER: reserved, nothing sends it today. Handle it, and any reason you don't know, the same way: the job is no longer yours."""
    updatedAt: str
    """When this happened."""


class JobUnassignedEventData(TypedDict):
    object: JobUnassignedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobUnassignedEvent(TypedDict):
    """`job.unassigned`: The job left your company.

    Sent when: a handover in the app gives the job to a rider outside the company. The reason `OTHER` is reserved, nothing sends it today.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.unassigned"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobUnassignedEventData


class JobChangedEventObjectStop(TypedDict):
    id: str
    """The stop."""
    kind: Union[Literal["PICKUP", "DROPOFF", "RETURN", "HANDOVER"], str]
    """What happens there."""
    position: Optional[int]
    """Its place in the route. Null when skipped or cancelled."""
    status: Union[Literal["PENDING", "EN_ROUTE", "ARRIVED", "COMPLETED", "FAILED", "SKIPPED", "CANCELLED"], str]
    """Where it is now."""


class JobChangedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    status: Union[Literal["ASSIGNING", "PACKAGE_ASSIGNED", "PACKAGE_COLLECTED", "IN_TRANSIT", "DELIVERED", "PARTIALLY_DELIVERED", "RETURNED", "CANCELLED"], str]
    """Where the job is now. ASSIGNING: still a request. A final state comes here only with TRIP_PAY_REVIEW."""
    riderId: Optional[str]
    """The rider who has the job. Null for a request, or while the job rests at a sorting centre, between two riders."""
    changes: List[Union[Literal["STATUS", "STOPS", "PAY", "EXPIRES_AT", "PAYMENT_MISSED", "TRIP_PAY_REVIEW"], str]]
    """What changed. For PAY, read the job. PAYMENT_MISSED: you accepted, the customer did not pay in time, and the request is open again. The rider who accepted can't accept it again; another rider of yours can, while the job lists them in offers. A collection sends separate STOPS and STATUS events. TRIP_PAY_REVIEW: staff decided about the pay of a failed pickup or drop-off; read the job. This one can come after the job is over."""
    expiresAt: Optional[str]
    """Answer the request before this. Null for a job."""
    stops: List[JobChangedEventObjectStop]
    """Every stop, in visiting order."""
    updatedAt: str
    """When this happened."""


class JobChangedEventData(TypedDict):
    object: JobChangedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobChangedEvent(TypedDict):
    """`job.changed`: The state, stops or pay of your job changed, or a request got more time or opened again.

    Sent when: the job or one of its stops moves to another state, stops are added or removed, the pay changes, the deadline of a request moves, or an accepted request is not paid in time and opens again, or staff decide about the pay of a failed pickup or drop-off. Not for a change that has its own event (assigned, cancelled, completed). A collection sends several events, first with STOPS and then with STATUS: read the job after each. With PAYMENT_MISSED and expiresAt null, none of your riders can take the job now; job.request_closed follows when the request ends.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.changed"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobChangedEventData


class JobCancelledEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    status: Literal["CANCELLED"]
    riderId: Optional[str]
    """The rider who had it. Tell them to stop. Null when the job was resting at a sorting centre, between two riders."""
    updatedAt: str
    """When this happened."""


class JobCancelledEventData(TypedDict):
    object: JobCancelledEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobCancelledEvent(TypedDict):
    """`job.cancelled`: Your job was cancelled.

    Sent when: the customer or Waysdrop cancels, or a failed pickup leaves nothing to deliver.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.cancelled"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobCancelledEventData


class JobCompletedEventObjectStop(TypedDict):
    id: str
    """The stop."""
    kind: Union[Literal["PICKUP", "DROPOFF", "RETURN", "HANDOVER"], str]
    """What happens there."""
    position: Optional[int]
    """Its place in the route. Null when skipped or cancelled."""
    status: Union[Literal["PENDING", "EN_ROUTE", "ARRIVED", "COMPLETED", "FAILED", "SKIPPED", "CANCELLED"], str]
    """Where it is now."""


class JobCompletedEventObject(TypedDict):
    object: Literal["job"]
    id: str
    """The job. Read it with GET /api/courier/jobs/{id}."""
    status: Union[Literal["DELIVERED", "PARTIALLY_DELIVERED", "RETURNED"], str]
    """DELIVERED: everything. PARTIALLY_DELIVERED: some of it. RETURNED: all went back to the sender."""
    riderId: str
    """The rider who did it."""
    stops: List[JobCompletedEventObjectStop]
    """Every stop, in visiting order."""
    updatedAt: str
    """When this happened."""


class JobCompletedEventData(TypedDict):
    object: JobCompletedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class JobCompletedEvent(TypedDict):
    """`job.completed`: Your job is over.

    Sent when: the last stop ends.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["job.completed"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: JobCompletedEventData


class RiderUpdatedEventObject(TypedDict):
    object: Literal["rider"]
    id: str
    """The rider's id, or the invitation's while nobody has accepted."""
    riderId: Optional[str]
    """The rider, for every other call. Null until they accept."""
    invitationId: Optional[str]
    """The invitation. Null for the owner."""
    status: Union[Literal["PENDING", "ACTIVE", "DECLINED", "EXPIRED", "DETACHED"], str]
    """Where they are with the company."""
    vehicleId: Optional[str]
    """The vehicle they ride. Null: none."""
    updatedAt: str
    """When this happened."""


class RiderUpdatedEventData(TypedDict):
    object: RiderUpdatedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class RiderUpdatedEvent(TypedDict):
    """`rider.updated`: A rider or an invitation changed.

    Sent when: an invitation is made, answered, withdrawn or runs out; a rider leaves or is removed; or their vehicle changes.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["rider.updated"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: RiderUpdatedEventData


class VehicleUpdatedEventObject(TypedDict):
    object: Literal["vehicle"]
    id: str
    """The vehicle."""
    typeId: str
    """What kind it is."""
    status: Union[Literal["AVAILABLE", "UNAVAILABLE", "IN_REPAIR", "FAULTY"], str]
    """Whether it can work."""
    approval: Union[Literal["VERIFIED", "UNVERIFIED"], str]
    """VERIFIED unless Waysdrop staff blocked it (UNVERIFIED)."""
    riderId: Optional[str]
    """Who rides it. Null: nobody."""
    removed: bool
    """True: you removed it."""
    updatedAt: str
    """When this happened."""


class VehicleUpdatedEventData(TypedDict):
    object: VehicleUpdatedEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class VehicleUpdatedEvent(TypedDict):
    """`vehicle.updated`: A vehicle changed.

    Sent when: a vehicle is added, changed, given to a rider, taken back or removed, or Waysdrop staff block it or allow it again.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["vehicle.updated"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: VehicleUpdatedEventData


class PingEventObject(TypedDict):
    object: Literal["ping"]
    id: str
    message: str


class PingEventData(TypedDict):
    object: PingEventObject
    """The job, rider or vehicle, as it is after the change."""
    previous: NotRequired[Dict[str, Any]]
    """Only the changed fields, when known."""


class PingEvent(TypedDict):
    """`ping`: A test event.

    Sent when: the owner sends a test event to an address on the courier website. `livemode` follows the address: true for a live one, false for a test one. No job changed. Answer with any 2xx.
    """

    id: str
    """`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled."""
    type: Literal["ping"]
    """What happened."""
    apiVersion: Union[Literal["2026-11-25"], str]
    """The shape of the body."""
    createdAt: str
    """When the change committed (UTC, ms precision)."""
    livemode: bool
    """True: a real job. False: a practice job."""
    account: CourierEventAccount
    """The Waysdrop account your webhook address belongs to."""
    sequence: int
    """Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than the last one you used. It can jump."""
    data: PingEventData


CourierEventType = Literal["job.requested", "job.request_closed", "job.assigned", "job.unassigned", "job.changed", "job.cancelled", "job.completed", "rider.updated", "vehicle.updated", "ping"]
"""The nine event types Waysdrop sends a courier company."""


COURIER_EVENT_TYPES: Final[Tuple[CourierEventType, ...]] = (
    "job.requested",
    "job.request_closed",
    "job.assigned",
    "job.unassigned",
    "job.changed",
    "job.cancelled",
    "job.completed",
    "rider.updated",
    "vehicle.updated",
    "ping",
)
"""The nine event types Waysdrop sends a courier company."""


CourierEvent = Union[
    JobRequestedEvent,
    JobRequestClosedEvent,
    JobAssignedEvent,
    JobUnassignedEvent,
    JobChangedEvent,
    JobCancelledEvent,
    JobCompletedEvent,
    RiderUpdatedEvent,
    VehicleUpdatedEvent,
    PingEvent,
]
"""A webhook event. Branch on `event["type"]`, and `event["data"]["object"]` has that event's fields. New types can appear: do nothing for one you don't know."""


class PracticeEventList(TypedDict):
    """What your webhook address would have got."""

    items: List[CourierEvent]
    """The last 100 practice events, newest first. No pages."""


class JobRequestPage(TypedDict):
    """A page of requests."""

    items: List[JobRequest]
    """Newest first. Empty: none now."""
    page: PageInfo
    """For the next page."""


class JobPage(TypedDict):
    """A page of jobs."""

    items: List[Job]
    """Newest first, without the customers' details."""
    page: PageInfo
    """For the next page."""


class AcceptJobRequest(TypedDict):
    """Who takes it."""

    riderId: str
    """A rider from the request's `offers`."""


class AcceptJobResult(TypedDict):
    """What accepting did."""

    status: Union[Literal["ASSIGNED", "PENDING_PAYMENT"], str]
    """`ASSIGNED`: the job is yours. `PENDING_PAYMENT`: the price is agreed and the customer pays now. Wait for `job.assigned` (paid, it is yours). If they miss `payBy`, you get `job.changed` with `PAYMENT_MISSED` and the request opens again. The rider who accepted can't accept this job again, not even at a higher price. Another rider of yours can, while `get_job` lists them in `offers`. If it answers `JOB_NOT_FOUND`, none of your riders can. `job.request_closed` means it is gone."""
    payBy: Optional[str]
    """With `PENDING_PAYMENT`: the customer has until then. Else null."""
    job: Optional[JobProgress]
    """The job. Null with `PENDING_PAYMENT`. Call `get_job` for the address and contacts."""


class DeclineJobRequest(TypedDict):
    """Who declines, and why."""

    riderIds: List[str]
    """Riders from the request's `offers`. Name all of them to refuse for the company."""
    reason: NotRequired[DeclineReason]
    """Why. Optional."""
    note: NotRequired[str]
    """More about it, for Waysdrop staff. Optional."""


class DeclineJobResult(TypedDict):
    """What declining did."""

    declinedRiderIds: List[str]
    """Riders whose offer has ended."""
    remainingRiderIds: List[str]
    """Your riders who can still take it. Empty: the request is closed for you."""


class AssignJobRequest(TypedDict):
    """From whom to whom."""

    riderId: str
    """The rider who gets the job."""
    expectedRiderId: str
    """The rider who has it now (the job's `riderId`). If that changed, nothing moves and you get 409 `JOB_RIDER_CHANGED`."""


class StartStopRequest(TypedDict):
    """Who is on the way."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""


class ArriveAtStopRequest(TypedDict):
    """Who arrived, and where they are."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""
    location: RiderLocation
    """Where they are now."""


class PhotoFallback(TypedDict):
    """Only for a pickup nobody can confirm."""

    reason: PhotoFallbackReason
    """Why."""
    note: NotRequired[str]
    """More about it. Required with `OTHER`."""


class CompleteStopRequest(TypedDict):
    """How the stop was finished."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""
    location: RiderLocation
    """Where the rider is now."""
    code: NotRequired[str]
    """The receiver's 4 digits. Required at a drop-off or return with `codeRequired: true`. Do not send it at a pickup. Keep it as text: `0482` is a real code."""
    proofIds: NotRequired[List[str]]
    """Up to one photo and one signature from `upload_proof`. Optional, except with `photoFallback` (one photo)."""
    receiverName: NotRequired[str]
    """Who took it. Optional. Drop-offs and returns only."""
    photoFallback: NotRequired[PhotoFallback]
    """Only at a pickup, when nobody can confirm the code."""


class FailStopRequest(TypedDict):
    """Why the stop could not be done."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""
    location: RiderLocation
    """Where the rider is now."""
    reason: StopFailReason
    """What happened."""
    note: NotRequired[str]
    """More about it. Optional."""


class StopActionResult(TypedDict):
    """What the action did."""

    stopId: str
    """The stop you acted on."""
    job: JobProgress
    """The job as it is now. Go on with `nextStopId`."""
    returnStopIds: List[str]
    """Returns to the sender that a failed drop-off added. Else empty."""
    skippedStopIds: List[str]
    """Drop-offs a failed pickup made pointless. Else empty."""
    tripPay: Optional[MoneyWire]
    """What the trip to a failed stop earns, after commission. For a drop-off, set only if staff checked it. Null when it earns nothing, while staff check it, and when they reject it."""
    tripPayReview: Optional[TripPayReview]
    """Set when Waysdrop staff check the trip pay of a failed pickup or drop-off before paying it. A drop-off is checked when only your server said the rider was there. Null: no check."""


class PickupCode(TypedDict):
    """What the rider shows at a pickup. Secret."""

    stopId: str
    """The pickup."""
    riderId: str
    """Only this rider may show it."""
    code: str
    """4 digits. Keep it as text."""
    qrText: str
    """Draw exactly this text as a QR code, unchanged: the same one the Waysdrop app shows. Works once. About 230 characters, so use the low error correction level (L), dark on a white background, and no logo."""
    expiresAt: str
    """The QR stops working then, about 45 seconds after you asked. Ask again for a new one, about every 30 seconds while it is on screen. The digits stay the same."""
    confirmBy: Union[Literal["STORE", "SENDER", "CONTACT"], str]
    """Who confirms: the `STORE`, the `SENDER` in their app, or the `CONTACT` at the pickup, through a link we send them."""
    linkSent: bool
    """True: the contact has their link."""


class UploadProofRequest(TypedDict):
    """One image for one stop."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""
    stopId: str
    """The stop it proves."""
    kind: Literal["PHOTO", "SIGNATURE"]
    """What the image is."""
    file: CourierFile
    """The image: JPG, PNG, WebP or AVIF, up to 9 MB."""


class Proof(TypedDict):
    """A stored image, not used yet."""

    id: str
    """Send it in `proofIds`."""
    kind: Union[Literal["PHOTO", "SIGNATURE"], str]
    """What it is."""
    stopId: str
    """The only stop it works for."""
    riderId: str
    """The only rider it works for."""
    expiresAt: str
    """It is deleted then if you have not used it."""


class Rider(TypedDict):
    """A rider, or an invitation nobody accepted yet."""

    id: Optional[str]
    """The rider. This is the `riderId` in every other call. Null until they accept the invitation."""
    invitationId: Optional[str]
    """The invitation. It stays after they accept, so you can match the two. Null for the owner."""
    status: Union[RiderStatus, str]
    """Where they are with your company."""
    role: Union[Literal["OWNER", "MEMBER"], str]
    """`OWNER`: the company owner, who can ride too. `MEMBER`: everyone else."""
    name: Optional[str]
    """Their name on Waysdrop, or the one you invited. Null when you gave none."""
    title: Optional[str]
    """Job title in your company. Null for the owner."""
    vehicleId: Optional[str]
    """The vehicle they ride. Null: none, so they get no jobs."""
    activeJobIds: List[str]
    """Jobs they have now."""
    lastSeenAt: Optional[str]
    """When we last got a position. Null: not in the last 24 hours, so they get no requests."""
    inviteExpiresAt: Optional[str]
    """When the invitation ends. Null unless `PENDING`."""
    createdAt: str
    """When they were invited or joined."""


class InvitedRider(TypedDict):
    """The invitation you sent, and whether we tell them about it."""

    id: Optional[str]
    """The rider. This is the `riderId` in every other call. Null until they accept the invitation."""
    invitationId: Optional[str]
    """The invitation. It stays after they accept, so you can match the two. Null for the owner."""
    status: Union[RiderStatus, str]
    """Where they are with your company."""
    role: Union[Literal["OWNER", "MEMBER"], str]
    """`OWNER`: the company owner, who can ride too. `MEMBER`: everyone else."""
    name: Optional[str]
    """Their name on Waysdrop, or the one you invited. Null when you gave none."""
    title: Optional[str]
    """Job title in your company. Null for the owner."""
    vehicleId: Optional[str]
    """The vehicle they ride. Null: none, so they get no jobs."""
    activeJobIds: List[str]
    """Jobs they have now."""
    lastSeenAt: Optional[str]
    """When we last got a position. Null: not in the last 24 hours, so they get no requests."""
    inviteExpiresAt: Optional[str]
    """When the invitation ends. Null unless `PENDING`."""
    createdAt: str
    """When they were invited or joined."""
    notice: Union[InvitationNotice, str]
    """Whether we tell them. It never tells whether the phone or email has a Waysdrop account."""


class RiderPage(TypedDict):
    """A page of riders."""

    items: List[Rider]
    """Newest first."""
    page: PageInfo
    """For the next page."""


class InviteRiderRequest(TypedDict):
    """Who to invite. At least a phone or an email."""

    name: str
    """Their name, for your list."""
    phone: NotRequired[str]
    """With country code. They must have verified this number on Waysdrop."""
    email: NotRequired[str]
    """They must have verified this address on Waysdrop."""
    title: NotRequired[str]
    """Job title. Left out: `Employee`."""


class UpdateRiderRequest(TypedDict):
    """What changes."""

    title: str
    """New job title."""


class RemovedRider(TypedDict):
    """Done."""

    id: Optional[str]
    """The rider. Null for a withdrawn invitation."""
    invitationId: Optional[str]
    """The invitation, when there was one."""
    status: Union[RiderStatus, str]
    """`DETACHED`, or `EXPIRED` for a withdrawn invitation."""


class RiderLocationEntry(TypedDict):
    """One rider."""

    riderId: str
    """The rider this is about. Required: we never guess it from the key."""
    lat: float
    """Latitude."""
    lon: float
    """Longitude."""
    accuracyM: NotRequired[float]
    """How exact it is, in metres, as the phone says. Left out: unknown, and no accuracy is counted in your favour."""
    capturedAt: NotRequired[str]
    """When the phone measured it. At most 2 minutes ago in a stop call, 60 seconds in `send_rider_locations`, and never in the future. Left out: now."""
    mocked: NotRequired[bool]
    """True when the phone says the position is simulated. Always pass it on when you know it. Left out: false."""


class RiderLocationsRequest(TypedDict):
    """Many riders in one call."""

    locations: List[RiderLocationEntry]
    """1 to 100 entries, each rider once."""


class RiderLocationsResultResult(TypedDict):
    """One result."""

    riderId: str
    """The rider."""
    saved: bool
    """True: this is their position now."""
    reason: Optional[Union[Literal["RIDER_NOT_FOUND", "TOO_SOON", "TOO_OLD", "PHONE_USED", "NOT_USED"], str]]
    """Why it was not saved. `RIDER_NOT_FOUND`: not a rider of yours; stop sending it. `TOO_SOON`: less than half a second after the last one. `TOO_OLD`: `capturedAt` is over 60 seconds old or in the future; check your clock. `PHONE_USED`: the rider's own Waysdrop app sent one in the last 60 seconds, and that counts. `NOT_USED`: we could not trust it. After the last four, send the next one as usual. Null when saved."""


class RiderLocationsResult(TypedDict):
    """One result per entry, in your order."""

    results: List[RiderLocationsResultResult]
    """The results."""


class VehiclePaper(TypedDict):
    """One paper of a vehicle. The file is never shown."""

    paper: Union[Literal["VEHICLE_INSURANCE", "VEHICLE_LICENSE", "DRIVER_LICENSE", "RIDERS_CARD", "HACKNEY_PERMIT", "CMR_PAPER", "NURTW_MEMBERSHIP_CARD"], str]
    """Which paper."""
    onFile: bool
    """True: we have it."""
    expiresOn: Optional[str]
    """The date on it. After that date the vehicle can lose jobs that need it. Null when nobody said."""


class VehicleType(TypedDict):
    """What it is."""

    id: str
    """From `list_vehicle_types`."""
    name: str
    """Its name."""


class Vehicle(TypedDict):
    """A vehicle of your company."""

    id: str
    """The vehicle."""
    type: VehicleType
    """What it is."""
    riderId: Optional[str]
    """Who rides it. Null: nobody."""
    status: Union[VehicleStatus, str]
    """Whether it can work."""
    approval: Union[VehicleApproval, str]
    """`VERIFIED` unless Waysdrop staff blocked it."""
    registrationNumber: Optional[str]
    """Number plate. Null when not given."""
    vin: Optional[str]
    """Chassis number. Null when not given."""
    make: Optional[str]
    """Maker. Null when not given."""
    model: Optional[str]
    """Model. Null when not given."""
    year: Optional[str]
    """Year made. Null when not given."""
    colour: Optional[str]
    """Colour. Null when not given."""
    imageUrl: str
    """A photo of it."""
    papers: List[VehiclePaper]
    """Its papers. Empty: none known."""
    createdAt: str
    """When it was added."""
    updatedAt: str
    """The last change."""


class VehiclePage(TypedDict):
    """A page of vehicles."""

    items: List[Vehicle]
    """Newest first."""
    page: PageInfo
    """For the next page."""


class AddVehicleRequest(TypedDict):
    """The new vehicle."""

    typeId: str
    """From `list_vehicle_types`."""
    registrationNumber: NotRequired[str]
    """Number plate."""
    vin: NotRequired[str]
    """Chassis number."""
    make: NotRequired[str]
    """Maker."""
    model: NotRequired[str]
    """Model."""
    year: str
    """Year made, 4 digits."""
    colour: NotRequired[str]
    """Colour."""
    imageUrl: str
    """A photo: the `imageUrl` from `upload_vehicle_photo`."""
    status: VehicleStatus
    """Whether it can work."""


class UpdateVehicleRequest(TypedDict):
    """Only what changes. A field you leave out stays as it is."""

    registrationNumber: NotRequired[str]
    """Number plate."""
    vin: NotRequired[str]
    """Chassis number."""
    make: NotRequired[str]
    """Maker."""
    model: NotRequired[str]
    """Model."""
    year: NotRequired[str]
    """Year made, 4 digits."""
    colour: NotRequired[str]
    """Colour."""
    imageUrl: NotRequired[str]
    """A photo: the `imageUrl` from `upload_vehicle_photo`."""
    status: NotRequired[VehicleStatus]
    """Whether it can work."""
    riderId: NotRequired[Optional[str]]
    """Who rides it. Null takes it back from its rider."""


class RemovedVehicle(TypedDict):
    """Done."""

    id: str
    """The vehicle."""
    removed: Literal[True]
    """Always true."""


class VehicleTypeList(TypedDict):
    """Every kind."""

    items: List[VehicleType]
    """All of them, by name. No pages."""


class UploadVehiclePhotoRequest(TypedDict):
    """One photo."""

    file: CourierFile
    """The photo: JPG, PNG, WebP or AVIF, up to 9 MB."""


class VehiclePhoto(TypedDict):
    """A stored photo."""

    imageUrl: str
    """Send it as `imageUrl`. Anyone with this address can see the photo."""
