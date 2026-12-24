#!/usr/bin/env python3
"""One practice job, from request to delivered. It rings nobody and moves no
money. You need a test key: the company's owner makes one on the courier
website, under API.

    export WAYSDROP_COURIER_KEY="wsc_test_..."
    python examples/courier/practice_job.py              # one drop-off
    python examples/courier/practice_job.py three_drops  # three of them
"""

from __future__ import annotations

import os
import sys

from waysdrop.courier import (
    CompleteStopRequest,
    CourierClient,
    CourierError,
    Job,
    JobRequest,
    JobStop,
    PracticeScenario,
)


def run(courier: CourierClient, scenario: PracticeScenario) -> None:
    account = courier.get_courier_account()
    if account["livemode"]:
        raise SystemExit("This is a live key. Use a test key here.")
    print(f"Hello, {account['company']['name']}")

    # 1. A customer books a delivery. In real life you hear it from `job.requested`.
    job_id = courier.create_practice_job({"scenario": scenario})["jobId"]

    # 2. Find the request, and a rider who can take it.
    request = find_request(courier, job_id)
    offer = request["offers"][0]
    pay = request["pay"]
    print(f"A request, for {pay['amountMinor']} {pay['currency']} (in the smallest unit)")

    # 3. Accept it for that rider.
    status = courier.accept_job(job_id, {"riderId": offer["riderId"]})["status"]
    if status != "ASSIGNED":
        raise SystemExit(f"Now {status}: the customer has to pay first.")
    print(f"{offer['riderName']} has the job")

    # 4. Run it, stop by stop. `nextStopId` is None when the job is over.
    job = courier.get_job(job_id)
    while job["object"] == "job" and job["nextStopId"]:
        stop = next(s for s in job["stops"] if s["id"] == job["nextStopId"])
        run_stop(courier, job, stop)
        print(f"{stop['kind']} {stop['position']} done")
        job = courier.get_job(job_id)
    print(f"The job is {job['status']}")

    # 5. What your webhook address would have received.
    events = courier.list_practice_events()["items"]
    ours = [event["type"] for event in reversed(events) if event["data"]["object"]["id"] == job_id]
    print(f"Events: {', '.join(ours)}")


def find_request(courier: CourierClient, job_id: str) -> JobRequest:
    for request in courier.list_job_requests():
        if request["id"] == job_id:
            return request
    raise SystemExit("The request is gone already. Run this again.")


def run_stop(courier: CourierClient, job: Job, stop: JobStop) -> None:
    rider_id = job["riderId"]
    if rider_id is None:
        raise SystemExit("No rider of yours has this job now.")
    practice = job["practice"]
    # In real life: where the rider's phone says they are.
    location = practice["standHere"]
    courier.arrive_at_stop(stop["id"], {"riderId": rider_id, "location": location})

    if stop["kind"] == "PICKUP" and stop["codeRequired"]:
        # The rider shows this code, and the sender confirms it. Never log it.
        courier.get_pickup_code(stop["id"], riderId=rider_id)
        courier.play_practice_event(job["id"], {"event": "sender_confirms_pickup"})
        return
    body: CompleteStopRequest = {"riderId": rider_id, "location": location}
    # At a drop-off the receiver tells the rider their code.
    if stop["codeRequired"]:
        body["code"] = practice["dropoffCode"]
    courier.complete_stop(stop["id"], body)


def main() -> None:
    scenario: PracticeScenario = "three_drops" if sys.argv[1:] == ["three_drops"] else "simple"
    with CourierClient(
        os.environ.get("WAYSDROP_COURIER_KEY"),
        base_url=os.environ.get("WAYSDROP_COURIER_BASE_URL"),  # leave it out: only for a test server of your own
    ) as courier:
        try:
            run(courier, scenario)
        except CourierError as err:
            print(f"{err.operation}: {err.message} ({err.code})", file=sys.stderr)
            print(err.next_step, file=sys.stderr)
            print(f"For support: {err.correlation_id}", file=sys.stderr)
            raise SystemExit(1) from None


if __name__ == "__main__":
    main()
