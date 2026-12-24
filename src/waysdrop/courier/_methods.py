# Made by contract/generate.py from the API contract. Do not edit: run `python contract/generate.py`.
# fmt: off
"""The methods of `CourierClient` and `AsyncCourierClient`."""

from __future__ import annotations

import threading
from typing import Any, Literal, Optional, cast

from waysdrop.courier._transport import Call, Options, route
from waysdrop.courier.contract import (
    AcceptJobRequest,
    AcceptJobResult,
    AddVehicleRequest,
    ArriveAtStopRequest,
    AssignJobRequest,
    CompleteStopRequest,
    CourierAccount,
    CreatePracticeJobRequest,
    DeclineJobRequest,
    DeclineJobResult,
    FailStopRequest,
    InvitedRider,
    InviteRiderRequest,
    Job,
    JobOrRequest,
    JobPage,
    JobProgress,
    JobRequest,
    JobRequestPage,
    PickupCode,
    PlayPracticeEventRequest,
    PracticeEventList,
    Proof,
    RemovedRider,
    RemovedVehicle,
    Rider,
    RiderLocationsRequest,
    RiderLocationsResult,
    RiderPage,
    StartStopRequest,
    StopActionResult,
    UpdateRiderRequest,
    UpdateVehicleRequest,
    UploadProofRequest,
    UploadVehiclePhotoRequest,
    Vehicle,
    VehiclePage,
    VehiclePhoto,
    VehicleTypeList,
)
from waysdrop.courier.pages import AsyncCourierList, CourierList


class SyncCourierMethods:
    """One method for each operation of the Courier API, with the operation's own name."""

    def _call(self, call: Call, options: Options) -> object:
        raise NotImplementedError

    def _list(self, call: Call, options: Options) -> CourierList[Any, Any]:
        raise NotImplementedError

    def get_courier_account(
        self,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierAccount:
        """Check your key.

        Make this call first. It proves the key works and shows your company, what the key may do and the limits in force.

        **Permission:** none; any courier key.

        Raises:
            CourierError: See its `code`.
        """
        return cast("CourierAccount", self._call(Call("getCourierAccount", "GET", "/me"), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def list_job_requests(
        self,
        *,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierList[JobRequestPage, JobRequest]:
        """Requests your riders can take.

        Jobs waiting for an answer. Each is listed once, with the riders of yours who can take it (`offers`) and when each offer ends.

        Waysdrop chooses who is asked. A rider is asked only when they are `ACTIVE`, ride a vehicle that is `AVAILABLE`, keep job requests switched on in the app, and sent a position in the last 24 hours (`send_rider_locations`). **An empty list usually means one of these is missing.**

        A request leaves the list when it is taken, declined, cancelled or out of time. Use the `job.requested` webhook to hear about new ones at once.

        **Permission:** `jobs:read`.

        Nothing is sent until you use it: `for item in ...` gives every item, page after page, and `...page()` gives one page.

        Args:
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("CourierList[JobRequestPage, JobRequest]", self._list(Call("listJobRequests", "GET", "/jobs/requests", query={"riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def list_jobs(
        self,
        *,
        state: Optional[Literal["ACTIVE", "PAST"]] = None,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierList[JobPage, Job]:
        """Your jobs.

        Jobs your riders accepted, here or in the app: running ones by default, `state=PAST` for finished and cancelled ones.

        No customer details in lists. Call `get_job` for those.

        **Permission:** `jobs:read`.

        Nothing is sent until you use it: `for item in ...` gives every item, page after page, and `...page()` gives one page.

        Args:
            state: `ACTIVE`: running jobs. `PAST`: finished and cancelled ones. Default `ACTIVE`.
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("CourierList[JobPage, Job]", self._list(Call("listJobs", "GET", "/jobs", query={"state": state, "riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def get_job(
        self,
        job_id: str,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> JobOrRequest:
        """One job, with the address and contacts.

        The only call that gives the customer's address and contact, and only while your company has the job. When it is over they are hidden again.

        If the id is a request you have not accepted, `data.object` is `job_request` and there is only the area. The answer is never cached.

        **Permission:** `jobs:read`.

        Args:
            job_id: The `id` of a request or job.

        Raises:
            CourierError: Codes to handle: `JOB_NOT_FOUND`.
        """
        return cast("JobOrRequest", self._call(Call("getJob", "GET", route("/jobs/{}", job_id)), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def accept_job(
        self,
        job_id: str,
        body: AcceptJobRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> AcceptJobResult:
        """Accept a request.

        Takes the job for one rider from the request's `offers`. The first stop is then on the way; you don't need to call anything for that. It also ends that rider's other requests: when none of your other riders can take one, you get `job.request_closed` for it.

        Next: call `get_job` for the address and contacts, and tell the rider. If `status` is `PENDING_PAYMENT`, the customer still has to pay (usually within 20 minutes): don't send the rider yet, and wait for `job.assigned`. If nobody pays in time, the request opens again; the second time, the job is cancelled. The rider who accepted can't accept this job again, not even at a higher price. Another rider of yours can, while `get_job` lists them in `offers`. If it answers `JOB_NOT_FOUND`, none of your riders can.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: Who takes it. A dict with the API's field names: see `AcceptJobRequest`.

        Raises:
            CourierError: Codes to handle: `ALREADY_ASSIGNED`, `OFFER_NOT_FOUND`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`.
        """
        return cast("AcceptJobResult", self._call(Call("acceptJob", "POST", route("/jobs/{}/accept", job_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def decline_job(
        self,
        job_id: str,
        body: DeclineJobRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> DeclineJobResult:
        """Decline a request.

        Ends the offers of the riders you name; your other riders keep theirs. A rider who declined is not asked again unless the price goes up. Declining twice is fine.

        If one of the riders has no offer and never had one, nobody is declined and you get `OFFER_NOT_FOUND`.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: Who declines, and why. A dict with the API's field names: see `DeclineJobRequest`.

        Raises:
            CourierError: Codes to handle: `OFFER_NOT_FOUND`, `RIDER_NOT_FOUND`.
        """
        return cast("DeclineJobResult", self._call(Call("declineJob", "POST", route("/jobs/{}/decline", job_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def assign_job(
        self,
        job_id: str,
        body: AssignJobRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Give the job to another of your riders.

        Only when you change your mind: `accept_job` already chose the first rider. It works while the job is `PACKAGE_ASSIGNED`. After collection the riders hand it over in the app.

        The new rider must be free and able to take the job, with a position from the last 24 hours (`send_rider_locations`), else `RIDER_NOT_ELIGIBLE` with `NO_LOCATION` or `LOCATION_STALE`. The old rider's pickup code stops working at once, so ask for a new one with `get_pickup_code`. The customer is told who comes. Your pay stays the same.

        `JOB_RIDER_CHANGED` names the rider who has the job now in `details.riderId`. When the job changed during your call, `riderId` can be missing: read the job again.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: From whom to whom. A dict with the API's field names: see `AssignJobRequest`.

        Raises:
            CourierError: Codes to handle: `JOB_ALREADY_COLLECTED`, `JOB_NOT_ACTIVE`, `JOB_NOT_FOUND`, `JOB_RIDER_CHANGED`, `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("JobProgress", self._call(Call("assignJob", "POST", route("/jobs/{}/assign", job_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def start_stop(
        self,
        stop_id: str,
        body: StartStopRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The rider is on the way.

        You rarely need this. Waysdrop does it when a job is accepted and when a stop is finished, so the stop in `nextStopId` is normally `EN_ROUTE` already. Calling it then changes nothing and answers normally.

        Use it when the stop's `actions` contain `START`.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Who is on the way. A dict with the API's field names: see `StartStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", self._call(Call("startStop", "POST", route("/stops/{}/on-the-way", stop_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def arrive_at_stop(
        self,
        stop_id: str,
        body: ArriveAtStopRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The rider arrived.

        Send where the rider is now. They must be within 300 metres of the stop. If the phone is unsure, up to 100 metres of `accuracyM` count in their favour. Calling it again when they already arrived is fine.

        Next: at a pickup, `get_pickup_code`. At a drop-off, `complete_stop`.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Who arrived, and where they are. A dict with the API's field names: see `ArriveAtStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", self._call(Call("arriveAtStop", "POST", route("/stops/{}/arrive", stop_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def get_pickup_code(
        self,
        stop_id: str,
        *,
        riderId: str,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> PickupCode:
        """The code the rider shows at a pickup.

        At a pickup the **rider shows** a code, and the person handing over scans or types it on their side. That finishes the pickup. You send nothing: wait for the `job.changed` webhook, or read `list_jobs` every 5 seconds until the stop is `COMPLETED` (one read covers all your running jobs). Don't loop on `get_job`: each read with customer details counts against `jobDetailReadsPerDay`. In a practice job, play `sender_confirms_pickup`.

        Show it on that rider's screen only. Don't store it, log it or send it to the sender. The answer is never cached. The first call may also send the pickup contact their link to confirm.

        A stop that is not a pickup is `STOP_NOT_FOUND`.

        A job on a sorting route has no code here: `QR_NOT_COLLECTABLE` with reason `NOT_READY`. Waiting doesn't change that. `get_job` shows `appOnly: SORTING_ROUTE`, and the rider runs the job in the Waysdrop app.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            riderId: The rider who has the job and will show the code.

        Raises:
            CourierError: Codes to handle: `QR_NOT_COLLECTABLE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`.
        """
        return cast("PickupCode", self._call(Call("getPickupCode", "GET", route("/stops/{}/pickup-code", stop_id), query={"riderId": riderId}), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def upload_proof(
        self,
        body: UploadProofRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Proof:
        """Upload a photo or signature.

        One image for one stop, as `multipart/form-data`. Then send its `id` in `proofIds` of `complete_stop`, within 24 hours. It works once, for that stop and rider.

        The image is private, and place data inside the file is removed. Up to 5 unused proofs per stop.

        **Permission:** `jobs:run`.

        Args:
            body: One image for one stop. A dict with the API's field names: see `UploadProofRequest`.

        Raises:
            CourierError: Codes to handle: `PROOF_LIMIT_REACHED`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`, `UPLOAD_HEIC_UNSUPPORTED`, `UPLOAD_NOT_AN_IMAGE`, `UPLOAD_TOO_LARGE`.
        """
        return cast("Proof", self._call(Call("uploadProof", "POST", "/proofs", upload=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def complete_stop(
        self,
        stop_id: str,
        body: CompleteStopRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """Finish a stop.

        **At a drop-off or return:** with `codeRequired: true`, ask the receiver for their 4-digit code and send it in `code`. A photo, signature and the receiver's name can go with it; they never replace the code. With `codeRequired: false`, send no code.

        **At a pickup:** with `codeRequired: true` you don't call this; the sender confirms the rider's code (`get_pickup_code`). Only if nobody there can, send one `PHOTO` proof and `photoFallback`: the pickup goes ahead and Waysdrop staff look at it later. With `codeRequired: false`, call this with just the location.

        The rider must be at the stop, as for `arrive_at_stop`. Wrong codes are counted per stop, here and in the app together: after 5 the stop is locked for a while and the receiver gets a new code. Finishing a finished stop is fine.

        Next: `job.nextStopId`. Null means the job is over.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: How the stop was finished. A dict with the API's field names: see `CompleteStopRequest`.

        Raises:
            CourierError: Codes to handle: `CODE_INVALID`, `CODE_LOCKED`, `CODE_UNAVAILABLE`, `COLLECTION_CONFIRM_REQUIRED`, `ON_SORTING_ROUTE`, `POD_UNPAID`, `PROOF_NOT_FOUND`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", self._call(Call("completeStop", "POST", route("/stops/{}/complete", stop_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def fail_stop(
        self,
        stop_id: str,
        body: FailStopRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The stop could not be done.

        **At a drop-off** the rider must have arrived, still be there and have waited 5 minutes (no wait for `UNSAFE`). The location you send must be under 2 minutes old. `details.refusal` (`StopFailRefusal`) says what is missing.

        **At a pickup** the rider can report it before or after arriving; `RECIPIENT_UNREACHABLE` only after.

        **A last wait of 10 minutes** starts for `RECIPIENT_UNREACHABLE`, and for a pickup where the rider had arrived (except `UNSAFE`). The stop then has `graceEndsAt` (see `get_job`), and stays `ARRIVED`. Until that time it can still be completed; after it, it fails by itself and you get `job.changed`. Reporting it again during the wait is `STOP_TRANSITION_CONFLICT` with `details.graceEndsAt`.

        A failed drop-off adds a `RETURN` stop: take the goods back. A failed pickup skips the drop-offs that needed it, and ends the job (`CANCELLED`) when nothing is left. A return can't fail: contact support.

        **Pay for a failed stop.** The trip can still earn pay: to a failed pickup, and to a failed drop-off and back. If only your API calls said where the rider was, and the rider's own Waysdrop app did not, staff check the trip before we pay it. We can also check other trips to a pickup. While they check, `tripPay` is null and `tripPayReview` is:
        ```
        { "status": "UNDER_REVIEW", "amount": { "amountMinor": "50000", "currency": "NGN" } }
        ```
        You see it in this answer when the stop fails at once, and always on the stop in `get_job`, also after the job is over. You need to do nothing: `job.changed` comes when it is `APPROVED` (paid, and `tripPay` is filled in) or `REJECTED` (not paid). This check is not needed when the rider had the Waysdrop app open at the stop, both on arriving and when it failed.

        A failed drop-off that waits still adds its `RETURN` stop at once: take the goods back as usual. Until staff approve, the job's `pay` leaves out the whole trip to that drop-off and back. A job that ends first is paid without it, and an approval pays it on its own.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Why the stop could not be done. A dict with the API's field names: see `FailStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", self._call(Call("failStop", "POST", route("/stops/{}/fail", stop_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def create_practice_job(
        self,
        body: CreatePracticeJobRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Make a practice job.

        Makes a request that the two invented riders can take, and your own practice riders who are ready (see Riders in practice). It rings nobody and moves no money. Next: `list_job_requests`.

        50 a day. Practice jobs are deleted after 7 days.

        **Permission:** `jobs:respond`.

        Args:
            body: Which kind. A dict with the API's field names: see `CreatePracticeJobRequest`.

        Raises:
            CourierError: Codes to handle: `TEST_KEY_REQUIRED`.
        """
        return cast("JobProgress", self._call(Call("createPracticeJob", "POST", "/practice/jobs", json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def play_practice_event(
        self,
        job_id: str,
        body: PlayPracticeEventRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Play the other side.

        Does what a sender, receiver, customer or another courier would do. Then see the answers and webhooks your system gets.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: What should happen. A dict with the API's field names: see `PlayPracticeEventRequest`.

        Raises:
            CourierError: Codes to handle: `JOB_NOT_FOUND`, `PRACTICE_EVENT_NOT_POSSIBLE`, `TEST_KEY_REQUIRED`.
        """
        return cast("JobProgress", self._call(Call("playPracticeEvent", "POST", route("/practice/jobs/{}/events", job_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def list_practice_events(
        self,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> PracticeEventList:
        """See your practice events.

        The same bodies a webhook address gets, so you can learn them before you have one. They cover practice jobs, riders and vehicles of the last 7 days.

        **Permission:** `jobs:read`.

        Raises:
            CourierError: Codes to handle: `TEST_KEY_REQUIRED`.
        """
        return cast("PracticeEventList", self._call(Call("listPracticeEvents", "GET", "/practice/events"), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def list_riders(
        self,
        *,
        status: Optional[Literal["PENDING", "ACTIVE", "DECLINED", "EXPIRED"]] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierList[RiderPage, Rider]:
        """Your riders.

        Active riders by default, the owner included. Use `status=PENDING` for open invitations.

        **Permission:** `riders:manage`.

        Nothing is sent until you use it: `for item in ...` gives every item, page after page, and `...page()` gives one page.

        Args:
            status: Only riders with this status. Default `ACTIVE`.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`.
        """
        return cast("CourierList[RiderPage, Rider]", self._list(Call("listRiders", "GET", "/riders", query={"status": status, "limit": limit, "cursor": cursor}), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def invite_rider(
        self,
        body: InviteRiderRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> InvitedRider:
        """Invite a rider.

        The rider must accept in the Waysdrop app within 7 days. Until then `id` is null and they get no jobs.

        They need a Waysdrop courier profile, a verified identity, the invited phone or email verified, and no vehicle of their own. If they have no account yet, ask them to make one with that phone or email. `rider.updated` tells you their answer: match it by `invitationId`.

        `notice` says whether we tell them. If not, tell them yourself. It never tells whether the phone or email has a Waysdrop account.

        Inviting the same phone or email again replaces the earlier invitation. Riders get the normal rider permissions; only the owner can change those, in Waysdrop.

        **Permission:** `riders:manage`.

        Args:
            body: Who to invite. At least a phone or an email. A dict with the API's field names: see `InviteRiderRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_ALREADY_ON_TEAM`, `RIDER_CONTACT_REQUIRED`, `RIDER_IS_OWNER`.
        """
        return cast("InvitedRider", self._call(Call("inviteRider", "POST", "/riders", json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def get_rider(
        self,
        rider_id: str,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> Rider:
        """One rider.

        By rider id, or by `invitationId`: before they accept you get the open invitation, after it the rider, with their `id`.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.

        Raises:
            CourierError: Codes to handle: `RIDER_NOT_FOUND`.
        """
        return cast("Rider", self._call(Call("getRider", "GET", route("/riders/{}", rider_id)), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def update_rider(
        self,
        rider_id: str,
        body: UpdateRiderRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Rider:
        """Change a rider's job title.

        Only the title can change. Name, phone and photo belong to the rider. To give them a vehicle, use `update_vehicle`. An invitation cannot be changed: send a new one.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.
            body: What changes. A dict with the API's field names: see `UpdateRiderRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_IS_OWNER`, `RIDER_NOT_FOUND`.
        """
        return cast("Rider", self._call(Call("updateRider", "PATCH", route("/riders/{}", rider_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def remove_rider(
        self,
        rider_id: str,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> RemovedRider:
        """Remove a rider or withdraw an invitation.

        Their vehicle becomes free. Past jobs stay in your lists. To withdraw an invitation, send its `invitationId`.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.

        Raises:
            CourierError: Codes to handle: `RIDER_HAS_ACTIVE_JOB`, `RIDER_IS_OWNER`, `RIDER_NOT_FOUND`.
        """
        return cast("RemovedRider", self._call(Call("removeRider", "DELETE", route("/riders/{}", rider_id), keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def send_rider_locations(
        self,
        body: RiderLocationsRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> RiderLocationsResult:
        """Send your riders' positions.

        Up to 100 riders in one call. Send about every 10 seconds for a rider on a job, and every minute for a free one. Without positions your riders get no requests, so send them even when nobody has a job.

        Each entry is judged alone, so one bad rider does not stop the others. Send what the phone measured and never make a position up.

        The rider's own phone wins: if their Waysdrop app sent a position in the last 60 seconds, yours is not used (`PHONE_USED`). That is normal; keep sending. No `Idempotency-Key` here: sending a position twice does no harm.

        **Permission:** `location:write`.

        Args:
            body: Many riders in one call. A dict with the API's field names: see `RiderLocationsRequest`.

        Raises:
            CourierError: See its `code`.
        """
        return cast("RiderLocationsResult", self._call(Call("sendRiderLocations", "POST", "/riders/locations", json=body), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def list_vehicles(
        self,
        *,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierList[VehiclePage, Vehicle]:
        """Your vehicles.

        Every vehicle of your company, with who rides it.

        **Permission:** `vehicles:manage`.

        Nothing is sent until you use it: `for item in ...` gives every item, page after page, and `...page()` gives one page.

        Args:
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("CourierList[VehiclePage, Vehicle]", self._list(Call("listVehicles", "GET", "/vehicles", query={"riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def add_vehicle(
        self,
        body: AddVehicleRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Vehicle:
        """Add a vehicle.

        1. `list_vehicle_types` for the type's id.
        2. `upload_vehicle_photo` for the `imageUrl`.
        3. Call this. The vehicle is ready at once, as in the app.
        4. Give it to a rider with `update_vehicle`. With `status: AVAILABLE` it can get jobs straight away.

        Waysdrop staff can block a vehicle later: `approval` is then `UNVERIFIED`, and it gets no new jobs until they allow it again.

        Papers (insurance, licences) are added in the app for now.

        **Permission:** `vehicles:manage`.

        Args:
            body: The new vehicle. A dict with the API's field names: see `AddVehicleRequest`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_ALREADY_EXISTS`, `VEHICLE_PHOTO_NOT_FOUND`, `VEHICLE_TYPE_NOT_FOUND`.
        """
        return cast("Vehicle", self._call(Call("addVehicle", "POST", "/vehicles", json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def list_vehicle_types(
        self,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> VehicleTypeList:
        """The kinds of vehicle.

        The list seldom changes, so you can keep it for a day.

        **Permission:** `vehicles:manage`.

        Raises:
            CourierError: See its `code`.
        """
        return cast("VehicleTypeList", self._call(Call("listVehicleTypes", "GET", "/vehicle-types"), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def upload_vehicle_photo(
        self,
        body: UploadVehiclePhotoRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> VehiclePhoto:
        """Upload a photo of a vehicle.

        One photo, as `multipart/form-data`. Use the answer in `add_vehicle` or `update_vehicle`. This photo is public: no people or papers in it.

        **Permission:** `vehicles:manage`.

        Args:
            body: One photo. A dict with the API's field names: see `UploadVehiclePhotoRequest`.

        Raises:
            CourierError: Codes to handle: `UPLOAD_HEIC_UNSUPPORTED`, `UPLOAD_NOT_AN_IMAGE`, `UPLOAD_TOO_LARGE`.
        """
        return cast("VehiclePhoto", self._call(Call("uploadVehiclePhoto", "POST", "/vehicle-photos", upload=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def get_vehicle(
        self,
        vehicle_id: str,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
    ) -> Vehicle:
        """One vehicle.

        A vehicle of your company.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_NOT_FOUND`.
        """
        return cast("Vehicle", self._call(Call("getVehicle", "GET", route("/vehicles/{}", vehicle_id)), Options(timeout=timeout, stop=stop, correlation_id=correlation_id)))

    def update_vehicle(
        self,
        vehicle_id: str,
        body: UpdateVehicleRequest,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Vehicle:
        """Change a vehicle or its rider.

        Send only what changes. `riderId` gives it to a rider, null takes it back. Its rider and status can't change while it is on a job. The type can't change: remove it and add the right one. The change counts at once.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.
            body: Only what changes. A field you leave out stays as it is. A dict with the API's field names: see `UpdateVehicleRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `VEHICLE_ALREADY_EXISTS`, `VEHICLE_NOT_FOUND`, `VEHICLE_ON_ACTIVE_JOB`, `VEHICLE_PHOTO_NOT_FOUND`.
        """
        return cast("Vehicle", self._call(Call("updateVehicle", "PATCH", route("/vehicles/{}", vehicle_id), json=body, keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    def remove_vehicle(
        self,
        vehicle_id: str,
        *,
        timeout: Optional[float] = None,
        stop: Optional[threading.Event] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> RemovedVehicle:
        """Remove a vehicle.

        Its rider gets no more jobs with it. Past jobs stay.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_NOT_FOUND`, `VEHICLE_ON_ACTIVE_JOB`.
        """
        return cast("RemovedVehicle", self._call(Call("removeVehicle", "DELETE", route("/vehicles/{}", vehicle_id), keyed=True), Options(timeout=timeout, stop=stop, correlation_id=correlation_id, idempotency_key=idempotency_key)))


class AsyncCourierMethods:
    """One method for each operation of the Courier API, with the operation's own name."""

    async def _call(self, call: Call, options: Options) -> object:
        raise NotImplementedError

    def _list(self, call: Call, options: Options) -> AsyncCourierList[Any, Any]:
        raise NotImplementedError

    async def get_courier_account(
        self,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> CourierAccount:
        """Check your key.

        Make this call first. It proves the key works and shows your company, what the key may do and the limits in force.

        **Permission:** none; any courier key.

        Raises:
            CourierError: See its `code`.
        """
        return cast("CourierAccount", await self._call(Call("getCourierAccount", "GET", "/me"), Options(timeout=timeout, correlation_id=correlation_id)))

    def list_job_requests(
        self,
        *,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncCourierList[JobRequestPage, JobRequest]:
        """Requests your riders can take.

        Jobs waiting for an answer. Each is listed once, with the riders of yours who can take it (`offers`) and when each offer ends.

        Waysdrop chooses who is asked. A rider is asked only when they are `ACTIVE`, ride a vehicle that is `AVAILABLE`, keep job requests switched on in the app, and sent a position in the last 24 hours (`send_rider_locations`). **An empty list usually means one of these is missing.**

        A request leaves the list when it is taken, declined, cancelled or out of time. Use the `job.requested` webhook to hear about new ones at once.

        **Permission:** `jobs:read`.

        Nothing is sent until you use it: `async for item in ...` gives every item, page after page, and `await ...page()` gives one page.

        Args:
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("AsyncCourierList[JobRequestPage, JobRequest]", self._list(Call("listJobRequests", "GET", "/jobs/requests", query={"riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, correlation_id=correlation_id)))

    def list_jobs(
        self,
        *,
        state: Optional[Literal["ACTIVE", "PAST"]] = None,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncCourierList[JobPage, Job]:
        """Your jobs.

        Jobs your riders accepted, here or in the app: running ones by default, `state=PAST` for finished and cancelled ones.

        No customer details in lists. Call `get_job` for those.

        **Permission:** `jobs:read`.

        Nothing is sent until you use it: `async for item in ...` gives every item, page after page, and `await ...page()` gives one page.

        Args:
            state: `ACTIVE`: running jobs. `PAST`: finished and cancelled ones. Default `ACTIVE`.
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("AsyncCourierList[JobPage, Job]", self._list(Call("listJobs", "GET", "/jobs", query={"state": state, "riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, correlation_id=correlation_id)))

    async def get_job(
        self,
        job_id: str,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> JobOrRequest:
        """One job, with the address and contacts.

        The only call that gives the customer's address and contact, and only while your company has the job. When it is over they are hidden again.

        If the id is a request you have not accepted, `data.object` is `job_request` and there is only the area. The answer is never cached.

        **Permission:** `jobs:read`.

        Args:
            job_id: The `id` of a request or job.

        Raises:
            CourierError: Codes to handle: `JOB_NOT_FOUND`.
        """
        return cast("JobOrRequest", await self._call(Call("getJob", "GET", route("/jobs/{}", job_id)), Options(timeout=timeout, correlation_id=correlation_id)))

    async def accept_job(
        self,
        job_id: str,
        body: AcceptJobRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> AcceptJobResult:
        """Accept a request.

        Takes the job for one rider from the request's `offers`. The first stop is then on the way; you don't need to call anything for that. It also ends that rider's other requests: when none of your other riders can take one, you get `job.request_closed` for it.

        Next: call `get_job` for the address and contacts, and tell the rider. If `status` is `PENDING_PAYMENT`, the customer still has to pay (usually within 20 minutes): don't send the rider yet, and wait for `job.assigned`. If nobody pays in time, the request opens again; the second time, the job is cancelled. The rider who accepted can't accept this job again, not even at a higher price. Another rider of yours can, while `get_job` lists them in `offers`. If it answers `JOB_NOT_FOUND`, none of your riders can.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: Who takes it. A dict with the API's field names: see `AcceptJobRequest`.

        Raises:
            CourierError: Codes to handle: `ALREADY_ASSIGNED`, `OFFER_NOT_FOUND`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`.
        """
        return cast("AcceptJobResult", await self._call(Call("acceptJob", "POST", route("/jobs/{}/accept", job_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def decline_job(
        self,
        job_id: str,
        body: DeclineJobRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> DeclineJobResult:
        """Decline a request.

        Ends the offers of the riders you name; your other riders keep theirs. A rider who declined is not asked again unless the price goes up. Declining twice is fine.

        If one of the riders has no offer and never had one, nobody is declined and you get `OFFER_NOT_FOUND`.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: Who declines, and why. A dict with the API's field names: see `DeclineJobRequest`.

        Raises:
            CourierError: Codes to handle: `OFFER_NOT_FOUND`, `RIDER_NOT_FOUND`.
        """
        return cast("DeclineJobResult", await self._call(Call("declineJob", "POST", route("/jobs/{}/decline", job_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def assign_job(
        self,
        job_id: str,
        body: AssignJobRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Give the job to another of your riders.

        Only when you change your mind: `accept_job` already chose the first rider. It works while the job is `PACKAGE_ASSIGNED`. After collection the riders hand it over in the app.

        The new rider must be free and able to take the job, with a position from the last 24 hours (`send_rider_locations`), else `RIDER_NOT_ELIGIBLE` with `NO_LOCATION` or `LOCATION_STALE`. The old rider's pickup code stops working at once, so ask for a new one with `get_pickup_code`. The customer is told who comes. Your pay stays the same.

        `JOB_RIDER_CHANGED` names the rider who has the job now in `details.riderId`. When the job changed during your call, `riderId` can be missing: read the job again.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: From whom to whom. A dict with the API's field names: see `AssignJobRequest`.

        Raises:
            CourierError: Codes to handle: `JOB_ALREADY_COLLECTED`, `JOB_NOT_ACTIVE`, `JOB_NOT_FOUND`, `JOB_RIDER_CHANGED`, `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("JobProgress", await self._call(Call("assignJob", "POST", route("/jobs/{}/assign", job_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def start_stop(
        self,
        stop_id: str,
        body: StartStopRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The rider is on the way.

        You rarely need this. Waysdrop does it when a job is accepted and when a stop is finished, so the stop in `nextStopId` is normally `EN_ROUTE` already. Calling it then changes nothing and answers normally.

        Use it when the stop's `actions` contain `START`.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Who is on the way. A dict with the API's field names: see `StartStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", await self._call(Call("startStop", "POST", route("/stops/{}/on-the-way", stop_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def arrive_at_stop(
        self,
        stop_id: str,
        body: ArriveAtStopRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The rider arrived.

        Send where the rider is now. They must be within 300 metres of the stop. If the phone is unsure, up to 100 metres of `accuracyM` count in their favour. Calling it again when they already arrived is fine.

        Next: at a pickup, `get_pickup_code`. At a drop-off, `complete_stop`.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Who arrived, and where they are. A dict with the API's field names: see `ArriveAtStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", await self._call(Call("arriveAtStop", "POST", route("/stops/{}/arrive", stop_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def get_pickup_code(
        self,
        stop_id: str,
        *,
        riderId: str,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> PickupCode:
        """The code the rider shows at a pickup.

        At a pickup the **rider shows** a code, and the person handing over scans or types it on their side. That finishes the pickup. You send nothing: wait for the `job.changed` webhook, or read `list_jobs` every 5 seconds until the stop is `COMPLETED` (one read covers all your running jobs). Don't loop on `get_job`: each read with customer details counts against `jobDetailReadsPerDay`. In a practice job, play `sender_confirms_pickup`.

        Show it on that rider's screen only. Don't store it, log it or send it to the sender. The answer is never cached. The first call may also send the pickup contact their link to confirm.

        A stop that is not a pickup is `STOP_NOT_FOUND`.

        A job on a sorting route has no code here: `QR_NOT_COLLECTABLE` with reason `NOT_READY`. Waiting doesn't change that. `get_job` shows `appOnly: SORTING_ROUTE`, and the rider runs the job in the Waysdrop app.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            riderId: The rider who has the job and will show the code.

        Raises:
            CourierError: Codes to handle: `QR_NOT_COLLECTABLE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`.
        """
        return cast("PickupCode", await self._call(Call("getPickupCode", "GET", route("/stops/{}/pickup-code", stop_id), query={"riderId": riderId}), Options(timeout=timeout, correlation_id=correlation_id)))

    async def upload_proof(
        self,
        body: UploadProofRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Proof:
        """Upload a photo or signature.

        One image for one stop, as `multipart/form-data`. Then send its `id` in `proofIds` of `complete_stop`, within 24 hours. It works once, for that stop and rider.

        The image is private, and place data inside the file is removed. Up to 5 unused proofs per stop.

        **Permission:** `jobs:run`.

        Args:
            body: One image for one stop. A dict with the API's field names: see `UploadProofRequest`.

        Raises:
            CourierError: Codes to handle: `PROOF_LIMIT_REACHED`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOP_NOT_FOUND`, `UPLOAD_HEIC_UNSUPPORTED`, `UPLOAD_NOT_AN_IMAGE`, `UPLOAD_TOO_LARGE`.
        """
        return cast("Proof", await self._call(Call("uploadProof", "POST", "/proofs", upload=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def complete_stop(
        self,
        stop_id: str,
        body: CompleteStopRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """Finish a stop.

        **At a drop-off or return:** with `codeRequired: true`, ask the receiver for their 4-digit code and send it in `code`. A photo, signature and the receiver's name can go with it; they never replace the code. With `codeRequired: false`, send no code.

        **At a pickup:** with `codeRequired: true` you don't call this; the sender confirms the rider's code (`get_pickup_code`). Only if nobody there can, send one `PHOTO` proof and `photoFallback`: the pickup goes ahead and Waysdrop staff look at it later. With `codeRequired: false`, call this with just the location.

        The rider must be at the stop, as for `arrive_at_stop`. Wrong codes are counted per stop, here and in the app together: after 5 the stop is locked for a while and the receiver gets a new code. Finishing a finished stop is fine.

        Next: `job.nextStopId`. Null means the job is over.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: How the stop was finished. A dict with the API's field names: see `CompleteStopRequest`.

        Raises:
            CourierError: Codes to handle: `CODE_INVALID`, `CODE_LOCKED`, `CODE_UNAVAILABLE`, `COLLECTION_CONFIRM_REQUIRED`, `ON_SORTING_ROUTE`, `POD_UNPAID`, `PROOF_NOT_FOUND`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", await self._call(Call("completeStop", "POST", route("/stops/{}/complete", stop_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def fail_stop(
        self,
        stop_id: str,
        body: FailStopRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> StopActionResult:
        """The stop could not be done.

        **At a drop-off** the rider must have arrived, still be there and have waited 5 minutes (no wait for `UNSAFE`). The location you send must be under 2 minutes old. `details.refusal` (`StopFailRefusal`) says what is missing.

        **At a pickup** the rider can report it before or after arriving; `RECIPIENT_UNREACHABLE` only after.

        **A last wait of 10 minutes** starts for `RECIPIENT_UNREACHABLE`, and for a pickup where the rider had arrived (except `UNSAFE`). The stop then has `graceEndsAt` (see `get_job`), and stays `ARRIVED`. Until that time it can still be completed; after it, it fails by itself and you get `job.changed`. Reporting it again during the wait is `STOP_TRANSITION_CONFLICT` with `details.graceEndsAt`.

        A failed drop-off adds a `RETURN` stop: take the goods back. A failed pickup skips the drop-offs that needed it, and ends the job (`CANCELLED`) when nothing is left. A return can't fail: contact support.

        **Pay for a failed stop.** The trip can still earn pay: to a failed pickup, and to a failed drop-off and back. If only your API calls said where the rider was, and the rider's own Waysdrop app did not, staff check the trip before we pay it. We can also check other trips to a pickup. While they check, `tripPay` is null and `tripPayReview` is:
        ```
        { "status": "UNDER_REVIEW", "amount": { "amountMinor": "50000", "currency": "NGN" } }
        ```
        You see it in this answer when the stop fails at once, and always on the stop in `get_job`, also after the job is over. You need to do nothing: `job.changed` comes when it is `APPROVED` (paid, and `tripPay` is filled in) or `REJECTED` (not paid). This check is not needed when the rider had the Waysdrop app open at the stop, both on arriving and when it failed.

        A failed drop-off that waits still adds its `RETURN` stop at once: take the goods back as usual. Until staff approve, the job's `pay` leaves out the whole trip to that drop-off and back. A job that ends first is paid without it, and an approval pays it on its own.

        **Permission:** `jobs:run`.

        Args:
            stop_id: The `id` of one of the job's `stops`.
            body: Why the stop could not be done. A dict with the API's field names: see `FailStopRequest`.

        Raises:
            CourierError: Codes to handle: `ON_SORTING_ROUTE`, `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `STOPS_INVALID_INPUT`, `STOP_NOT_FOUND`, `STOP_OUT_OF_ORDER`, `STOP_TRANSITION_CONFLICT`, `TOO_FAR_FROM_STOP`, `TRANSFER_IN_PROGRESS`.
        """
        return cast("StopActionResult", await self._call(Call("failStop", "POST", route("/stops/{}/fail", stop_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def create_practice_job(
        self,
        body: CreatePracticeJobRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Make a practice job.

        Makes a request that the two invented riders can take, and your own practice riders who are ready (see Riders in practice). It rings nobody and moves no money. Next: `list_job_requests`.

        50 a day. Practice jobs are deleted after 7 days.

        **Permission:** `jobs:respond`.

        Args:
            body: Which kind. A dict with the API's field names: see `CreatePracticeJobRequest`.

        Raises:
            CourierError: Codes to handle: `TEST_KEY_REQUIRED`.
        """
        return cast("JobProgress", await self._call(Call("createPracticeJob", "POST", "/practice/jobs", json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def play_practice_event(
        self,
        job_id: str,
        body: PlayPracticeEventRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JobProgress:
        """Play the other side.

        Does what a sender, receiver, customer or another courier would do. Then see the answers and webhooks your system gets.

        **Permission:** `jobs:respond`.

        Args:
            job_id: The `id` of a request or job.
            body: What should happen. A dict with the API's field names: see `PlayPracticeEventRequest`.

        Raises:
            CourierError: Codes to handle: `JOB_NOT_FOUND`, `PRACTICE_EVENT_NOT_POSSIBLE`, `TEST_KEY_REQUIRED`.
        """
        return cast("JobProgress", await self._call(Call("playPracticeEvent", "POST", route("/practice/jobs/{}/events", job_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def list_practice_events(
        self,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> PracticeEventList:
        """See your practice events.

        The same bodies a webhook address gets, so you can learn them before you have one. They cover practice jobs, riders and vehicles of the last 7 days.

        **Permission:** `jobs:read`.

        Raises:
            CourierError: Codes to handle: `TEST_KEY_REQUIRED`.
        """
        return cast("PracticeEventList", await self._call(Call("listPracticeEvents", "GET", "/practice/events"), Options(timeout=timeout, correlation_id=correlation_id)))

    def list_riders(
        self,
        *,
        status: Optional[Literal["PENDING", "ACTIVE", "DECLINED", "EXPIRED"]] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncCourierList[RiderPage, Rider]:
        """Your riders.

        Active riders by default, the owner included. Use `status=PENDING` for open invitations.

        **Permission:** `riders:manage`.

        Nothing is sent until you use it: `async for item in ...` gives every item, page after page, and `await ...page()` gives one page.

        Args:
            status: Only riders with this status. Default `ACTIVE`.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`.
        """
        return cast("AsyncCourierList[RiderPage, Rider]", self._list(Call("listRiders", "GET", "/riders", query={"status": status, "limit": limit, "cursor": cursor}), Options(timeout=timeout, correlation_id=correlation_id)))

    async def invite_rider(
        self,
        body: InviteRiderRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> InvitedRider:
        """Invite a rider.

        The rider must accept in the Waysdrop app within 7 days. Until then `id` is null and they get no jobs.

        They need a Waysdrop courier profile, a verified identity, the invited phone or email verified, and no vehicle of their own. If they have no account yet, ask them to make one with that phone or email. `rider.updated` tells you their answer: match it by `invitationId`.

        `notice` says whether we tell them. If not, tell them yourself. It never tells whether the phone or email has a Waysdrop account.

        Inviting the same phone or email again replaces the earlier invitation. Riders get the normal rider permissions; only the owner can change those, in Waysdrop.

        **Permission:** `riders:manage`.

        Args:
            body: Who to invite. At least a phone or an email. A dict with the API's field names: see `InviteRiderRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_ALREADY_ON_TEAM`, `RIDER_CONTACT_REQUIRED`, `RIDER_IS_OWNER`.
        """
        return cast("InvitedRider", await self._call(Call("inviteRider", "POST", "/riders", json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def get_rider(
        self,
        rider_id: str,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> Rider:
        """One rider.

        By rider id, or by `invitationId`: before they accept you get the open invitation, after it the rider, with their `id`.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.

        Raises:
            CourierError: Codes to handle: `RIDER_NOT_FOUND`.
        """
        return cast("Rider", await self._call(Call("getRider", "GET", route("/riders/{}", rider_id)), Options(timeout=timeout, correlation_id=correlation_id)))

    async def update_rider(
        self,
        rider_id: str,
        body: UpdateRiderRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Rider:
        """Change a rider's job title.

        Only the title can change. Name, phone and photo belong to the rider. To give them a vehicle, use `update_vehicle`. An invitation cannot be changed: send a new one.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.
            body: What changes. A dict with the API's field names: see `UpdateRiderRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_IS_OWNER`, `RIDER_NOT_FOUND`.
        """
        return cast("Rider", await self._call(Call("updateRider", "PATCH", route("/riders/{}", rider_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def remove_rider(
        self,
        rider_id: str,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> RemovedRider:
        """Remove a rider or withdraw an invitation.

        Their vehicle becomes free. Past jobs stay in your lists. To withdraw an invitation, send its `invitationId`.

        **Permission:** `riders:manage`.

        Args:
            rider_id: The rider's `id`, or the `invitationId`. To read a rider, the `invitationId` also works after they accept; to withdraw, only while the invitation is open.

        Raises:
            CourierError: Codes to handle: `RIDER_HAS_ACTIVE_JOB`, `RIDER_IS_OWNER`, `RIDER_NOT_FOUND`.
        """
        return cast("RemovedRider", await self._call(Call("removeRider", "DELETE", route("/riders/{}", rider_id), keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def send_rider_locations(
        self,
        body: RiderLocationsRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> RiderLocationsResult:
        """Send your riders' positions.

        Up to 100 riders in one call. Send about every 10 seconds for a rider on a job, and every minute for a free one. Without positions your riders get no requests, so send them even when nobody has a job.

        Each entry is judged alone, so one bad rider does not stop the others. Send what the phone measured and never make a position up.

        The rider's own phone wins: if their Waysdrop app sent a position in the last 60 seconds, yours is not used (`PHONE_USED`). That is normal; keep sending. No `Idempotency-Key` here: sending a position twice does no harm.

        **Permission:** `location:write`.

        Args:
            body: Many riders in one call. A dict with the API's field names: see `RiderLocationsRequest`.

        Raises:
            CourierError: See its `code`.
        """
        return cast("RiderLocationsResult", await self._call(Call("sendRiderLocations", "POST", "/riders/locations", json=body), Options(timeout=timeout, correlation_id=correlation_id)))

    def list_vehicles(
        self,
        *,
        riderId: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> AsyncCourierList[VehiclePage, Vehicle]:
        """Your vehicles.

        Every vehicle of your company, with who rides it.

        **Permission:** `vehicles:manage`.

        Nothing is sent until you use it: `async for item in ...` gives every item, page after page, and `await ...page()` gives one page.

        Args:
            riderId: Only for this rider. Left out: all your riders.
            limit: How many per page, 1 to 50. Default 20.
            cursor: `page.nextCursor` of the page before. Leave it out for the first page. Keep the other filters the same. Anything we did not give answers `INVALID_CURSOR`.

        Raises:
            CourierError: Codes to handle: `INVALID_CURSOR`, `RIDER_NOT_FOUND`.
        """
        return cast("AsyncCourierList[VehiclePage, Vehicle]", self._list(Call("listVehicles", "GET", "/vehicles", query={"riderId": riderId, "limit": limit, "cursor": cursor}), Options(timeout=timeout, correlation_id=correlation_id)))

    async def add_vehicle(
        self,
        body: AddVehicleRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Vehicle:
        """Add a vehicle.

        1. `list_vehicle_types` for the type's id.
        2. `upload_vehicle_photo` for the `imageUrl`.
        3. Call this. The vehicle is ready at once, as in the app.
        4. Give it to a rider with `update_vehicle`. With `status: AVAILABLE` it can get jobs straight away.

        Waysdrop staff can block a vehicle later: `approval` is then `UNVERIFIED`, and it gets no new jobs until they allow it again.

        Papers (insurance, licences) are added in the app for now.

        **Permission:** `vehicles:manage`.

        Args:
            body: The new vehicle. A dict with the API's field names: see `AddVehicleRequest`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_ALREADY_EXISTS`, `VEHICLE_PHOTO_NOT_FOUND`, `VEHICLE_TYPE_NOT_FOUND`.
        """
        return cast("Vehicle", await self._call(Call("addVehicle", "POST", "/vehicles", json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def list_vehicle_types(
        self,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> VehicleTypeList:
        """The kinds of vehicle.

        The list seldom changes, so you can keep it for a day.

        **Permission:** `vehicles:manage`.

        Raises:
            CourierError: See its `code`.
        """
        return cast("VehicleTypeList", await self._call(Call("listVehicleTypes", "GET", "/vehicle-types"), Options(timeout=timeout, correlation_id=correlation_id)))

    async def upload_vehicle_photo(
        self,
        body: UploadVehiclePhotoRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> VehiclePhoto:
        """Upload a photo of a vehicle.

        One photo, as `multipart/form-data`. Use the answer in `add_vehicle` or `update_vehicle`. This photo is public: no people or papers in it.

        **Permission:** `vehicles:manage`.

        Args:
            body: One photo. A dict with the API's field names: see `UploadVehiclePhotoRequest`.

        Raises:
            CourierError: Codes to handle: `UPLOAD_HEIC_UNSUPPORTED`, `UPLOAD_NOT_AN_IMAGE`, `UPLOAD_TOO_LARGE`.
        """
        return cast("VehiclePhoto", await self._call(Call("uploadVehiclePhoto", "POST", "/vehicle-photos", upload=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def get_vehicle(
        self,
        vehicle_id: str,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> Vehicle:
        """One vehicle.

        A vehicle of your company.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_NOT_FOUND`.
        """
        return cast("Vehicle", await self._call(Call("getVehicle", "GET", route("/vehicles/{}", vehicle_id)), Options(timeout=timeout, correlation_id=correlation_id)))

    async def update_vehicle(
        self,
        vehicle_id: str,
        body: UpdateVehicleRequest,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Vehicle:
        """Change a vehicle or its rider.

        Send only what changes. `riderId` gives it to a rider, null takes it back. Its rider and status can't change while it is on a job. The type can't change: remove it and add the right one. The change counts at once.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.
            body: Only what changes. A field you leave out stays as it is. A dict with the API's field names: see `UpdateVehicleRequest`.

        Raises:
            CourierError: Codes to handle: `RIDER_NOT_ELIGIBLE`, `RIDER_NOT_FOUND`, `VEHICLE_ALREADY_EXISTS`, `VEHICLE_NOT_FOUND`, `VEHICLE_ON_ACTIVE_JOB`, `VEHICLE_PHOTO_NOT_FOUND`.
        """
        return cast("Vehicle", await self._call(Call("updateVehicle", "PATCH", route("/vehicles/{}", vehicle_id), json=body, keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))

    async def remove_vehicle(
        self,
        vehicle_id: str,
        *,
        timeout: Optional[float] = None,
        correlation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> RemovedVehicle:
        """Remove a vehicle.

        Its rider gets no more jobs with it. Past jobs stay.

        **Permission:** `vehicles:manage`.

        Args:
            vehicle_id: The vehicle's `id`.

        Raises:
            CourierError: Codes to handle: `VEHICLE_NOT_FOUND`, `VEHICLE_ON_ACTIVE_JOB`.
        """
        return cast("RemovedVehicle", await self._call(Call("removeVehicle", "DELETE", route("/vehicles/{}", vehicle_id), keyed=True), Options(timeout=timeout, correlation_id=correlation_id, idempotency_key=idempotency_key)))
