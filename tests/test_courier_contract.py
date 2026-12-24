"""Every method of both courier clients against `contract/courier/openapi/courier-api.yaml`:
each is really called, and what arrives is compared with the contract."""

from __future__ import annotations

import asyncio
import importlib.util
import inspect
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest
from courier_stub import TEST_KEY, Reply, Stub
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from waysdrop.courier import (
    COURIER_ERRORS,
    COURIER_EVENT_TYPES,
    AsyncCourierClient,
    CourierClient,
)

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("courier_generate", ROOT / "contract" / "generate.py")
assert _spec is not None and _spec.loader is not None
generate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate)

CONTRACT = generate.read_contract()
OPERATIONS = generate.operations_of(CONTRACT)
IMAGE = b"not a real image"
# What httpx adds by itself.
HTTP_HEADERS = {"host", "accept-encoding", "connection", "user-agent", "content-length"}


def retrieve(uri: str) -> Resource:
    path = Path(url2pathname(urlsplit(uri).path))
    return Resource.from_contents(json.loads(path.read_text()), default_specification=DRAFT202012)


CONTRACT_URI = generate.CONTRACT_FILE.as_uri()
REGISTRY = Registry(retrieve=retrieve).with_resource(
    CONTRACT_URI, Resource.from_contents(CONTRACT, default_specification=DRAFT202012)
)


def problems(value: Any, schema: dict) -> list[str]:
    pointer = schema["$ref"][1:]
    validator = Draft202012Validator({"$ref": f"{CONTRACT_URI}#{pointer}"}, registry=REGISTRY)
    return [error.message for error in validator.iter_errors(value)]


def test_the_made_files_are_what_the_contract_gives():
    for path, text in generate.generate().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name}: run `python contract/generate.py`"


def test_both_clients_have_exactly_the_operations_of_the_contract():
    names = sorted(generate.snake(operation_id) for operation_id, _, _, _ in OPERATIONS)
    assert len(names) == 29
    for client, own in ((CourierClient, {"close"}), (AsyncCourierClient, {"aclose"})):
        public = {name for name in dir(client) if not name.startswith("_")}
        assert sorted(public - own) == names
    # The two take the same arguments, but only the sync one has `stop`.
    for name in names:
        sync = inspect.signature(getattr(CourierClient, name)).parameters
        asynchronous = inspect.signature(getattr(AsyncCourierClient, name)).parameters
        assert [p for p in sync if p != "stop"] == list(asynchronous), name


def test_the_error_codes_and_event_types_are_those_of_the_contract():
    assert list(COURIER_ERRORS) == CONTRACT["components"]["schemas"]["CourierErrorCode"]["enum"]
    for code, status, meaning, todo in generate.error_codes_of(CONTRACT):
        assert COURIER_ERRORS[code] == (status, meaning, todo)
    assert len(COURIER_EVENT_TYPES) == 10
    assert list(COURIER_EVENT_TYPES) == [kind for kind, _, _ in generate.events_of(CONTRACT)]


@pytest.mark.parametrize("operation_id,method,path,operation", OPERATIONS, ids=[o[0] for o in OPERATIONS])
def test_operation(operation_id: str, method: str, path: str, operation: dict) -> None:
    status, example, data_schema = generate.answer_of(operation)
    parameters = [generate.deref(CONTRACT, p) for p in operation.get("parameters", [])]
    ids = [p["schema"]["example"] for p in parameters if p["in"] == "path"]
    query = {p["name"]: p["schema"]["example"] for p in parameters if p["in"] == "query"}
    keyed = next((p for p in parameters if p["name"] == "Idempotency-Key"), None)
    body = generate.body_of(operation)
    is_form = body is not None and body[0] == "multipart/form-data"
    arguments: list[Any] = list(ids)
    if body:
        arguments.append({**body[2], "file": IMAGE} if is_form else body[2])
    name = generate.snake(operation_id)
    paged = "page" in generate.deref(CONTRACT, data_schema).get("properties", {})

    def call_sync(base_url: str) -> Any:
        with CourierClient(TEST_KEY, base_url=base_url) as client:
            result = getattr(client, name)(*arguments, **query)
            return result.page() if paged else result

    def call_async(base_url: str) -> Any:
        async def run() -> Any:
            async with AsyncCourierClient(TEST_KEY, base_url=base_url) as client:
                result = getattr(client, name)(*arguments, **query)
                return await (result.page() if paged else result)

        return asyncio.run(run())

    for call in (call_sync, call_async):
        with Stub(lambda _request, _index: Reply(status, example)) as stub:
            result = call(stub.base_url)

        # The answer: its `data`, whole and unchanged.
        assert result == example["data"]
        assert problems(result, data_schema) == []

        # The request.
        [got] = stub.requests
        assert got.method == method
        expected = path
        for parameter, value in zip((p for p in parameters if p["in"] == "path"), ids):
            expected = expected.replace("{" + parameter["name"] + "}", value)
        assert got.path == expected
        assert sorted(got.query) == sorted((k, str(v)) for k, v in query.items())

        # The headers: the key, and an Idempotency-Key exactly where the contract has one.
        headers = {k: v for k, v in got.headers.items() if k not in HTTP_HEADERS}
        assert headers.pop("api-key") == TEST_KEY
        sent_key = headers.pop("idempotency-key", None)
        if keyed:
            assert sent_key and re.fullmatch(keyed["schema"]["pattern"], sent_key)
        else:
            assert sent_key is None
        assert headers.pop("accept") == "application/json"
        content_type = headers.pop("content-type", None)
        assert headers == {}

        # The body.
        if body is None:
            assert got.raw == b"" and content_type is None
            continue
        kind, schema, sent = body
        assert content_type is not None and content_type.split(";")[0] == kind
        if not is_form:
            assert got.json == sent
            assert problems(got.json, schema) == []
            continue
        parts = got.form()
        # The file goes last, and is always named `image`.
        assert parts[-1] == ("file", "image", IMAGE)
        fields = {part: content.decode() for part, _, content in parts[:-1]}
        assert {**fields, "file": sent["file"]} == sent
        assert problems({**fields, "file": ""}, schema) == []
