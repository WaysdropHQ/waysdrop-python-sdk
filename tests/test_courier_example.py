"""Runs the example as a program against a small stand-in for practice mode, which
refuses a step out of order. Also checks the Python in the README."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from courier_stub import TEST_KEY, Reply, Request, Stub, api_error, ok

from waysdrop.courier import CourierClient

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "courier" / "practice_job.py"
_spec = importlib.util.spec_from_file_location("courier_generate", ROOT / "contract" / "generate.py")
assert _spec is not None and _spec.loader is not None
generate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate)

EXAMPLES: dict[str, Any] = {
    operation_id: generate.answer_of(operation)[1]["data"]
    for operation_id, _, _, operation in generate.operations_of(generate.read_contract())
}
DROP_CODE = "0482"


class PracticeServer:
    """A practice job with one pickup and `drops` drop-offs."""

    def __init__(self, drops: int) -> None:
        self.job_id = EXAMPLES["createPracticeJob"]["jobId"]
        self.rider_id = EXAMPLES["listJobRequests"]["items"][0]["offers"][0]["riderId"]
        template = EXAMPLES["getJob"]["stops"][0]
        self.stops = [
            {
                **template,
                "id": f"stop-{i}",
                "kind": "PICKUP" if i == 0 else "DROPOFF",
                "position": i + 1,
                "codeRequired": True,
            }
            for i in range(drops + 1)
        ]
        self.taken = False
        self.arrived = False
        self.next = 0

    def place(self) -> dict[str, float]:
        return {"lat": 6 + self.next / 10, "lon": 3}

    def job(self) -> dict[str, Any]:
        done = self.next >= len(self.stops)
        practice = EXAMPLES["listJobRequests"]["items"][0]["practice"]
        return {
            **EXAMPLES["getJob"],
            "id": self.job_id,
            "riderId": self.rider_id,
            "status": "DELIVERED" if done else "IN_TRANSIT",
            "nextStopId": None if done else self.stops[self.next]["id"],
            "stops": self.stops,
            "practice": {**practice, "dropoffCode": DROP_CODE, "standHere": self.place()},
        }

    def finish(self) -> Reply:
        self.next += 1
        self.arrived = False
        return ok({})

    def __call__(self, request: Request, _index: int) -> Reply:
        body = request.json if request.raw else {}
        path = request.path.replace("/api/courier", "").replace(self.job_id, "{job}")
        call = f"{request.method} {path}"
        stop = self.stops[self.next]["id"] if self.next < len(self.stops) else None
        here = body.get("riderId") == self.rider_id and body.get("location", {}).get("lat") == self.place()["lat"]
        conflict = api_error(409, "STOP_TRANSITION_CONFLICT")
        if call == "GET /me":
            return ok(EXAMPLES["getCourierAccount"])
        if call == "POST /practice/jobs":
            return ok(EXAMPLES["createPracticeJob"], 201)
        if call == "GET /jobs/requests":
            return ok(EXAMPLES["listJobRequests"])
        if call == "POST /jobs/{job}/accept":
            self.taken = body.get("riderId") == self.rider_id
            return ok({"status": "ASSIGNED", "payBy": None, "job": None})
        if call == "GET /jobs/{job}":
            return ok(self.job()) if self.taken else api_error(404, "JOB_NOT_FOUND")
        if call == f"POST /stops/{stop}/arrive":
            self.arrived = here
            return ok({}) if here else api_error(422, "TOO_FAR_FROM_STOP")
        if call == f"GET /stops/{stop}/pickup-code":
            return ok(EXAMPLES["getPickupCode"]) if self.arrived else conflict
        if call == "POST /practice/jobs/{job}/events":
            right = self.arrived and self.next == 0 and body.get("event") == "sender_confirms_pickup"
            return self.finish() if right else conflict
        if call == f"POST /stops/{stop}/complete":
            right = self.arrived and here and self.next > 0 and body.get("code") == DROP_CODE
            return self.finish() if right else conflict
        if call == "GET /practice/events":
            return ok(EXAMPLES["listPracticeEvents"])
        return api_error(404, "NOT_FOUND")


def start(base_url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "WAYSDROP_COURIER_KEY": TEST_KEY,
        "WAYSDROP_COURIER_BASE_URL": base_url,
    }
    return subprocess.run(
        [sys.executable, str(EXAMPLE), *arguments], env=env, capture_output=True, text=True, timeout=30
    )


@pytest.mark.parametrize("scenario,drops", [("simple", 1), ("three_drops", 3)])
def test_the_example_runs_a_whole_job_and_shows_no_code_or_key(scenario: str, drops: int) -> None:
    with Stub(PracticeServer(drops)) as stub:
        done = start(stub.base_url, scenario)
    assert (done.returncode, done.stderr) == (0, "")
    assert "PICKUP 1 done" in done.stdout
    assert len(re.findall(r"DROPOFF \d done", done.stdout)) == drops
    assert "The job is DELIVERED" in done.stdout
    for secret in (DROP_CODE, EXAMPLES["getPickupCode"]["code"], TEST_KEY):
        assert secret not in done.stdout


def test_the_example_says_what_to_do_when_a_call_fails() -> None:
    with Stub(lambda _r, _i: api_error(401, "API_KEY_REVOKED")) as stub:
        done = start(stub.base_url)
    assert done.returncode == 1
    assert re.search(r"getCourierAccount: .*\(API_KEY_REVOKED\)\nWhat to do about", done.stderr)


def test_the_python_in_the_readme_compiles_and_names_real_methods() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("\n## Courier API")[1].split("\n## ")[0]
    blocks = re.findall(r"```python\n(.*?)```", section, re.S)
    assert len(blocks) >= 6
    for block in blocks:
        compile(block, "README.md", "exec", flags=0x2000)  # PyCF_ALLOW_TOP_LEVEL_AWAIT
    used = set(re.findall(r"\bcourier\.(\w+)\(", section))
    assert used and all(hasattr(CourierClient, name) for name in used), used
