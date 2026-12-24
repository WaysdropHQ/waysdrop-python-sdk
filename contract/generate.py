"""Makes the courier module's types and methods from `contract/courier`.

    python contract/generate.py                                  # only make the files again
    python contract/generate.py ../waysdrop-api-spec origin/main # first copy the contract at that ref

It writes `src/waysdrop/courier/contract.py` (every type, error code and event),
`_methods.py` (the sync and async methods) and `__init__.py` (the module's names),
with the contract's own words as docstrings. A schema shape this file does not know is an error, never a
guess. Needs PyYAML (`pip install -e ".[dev]"`).
"""

from __future__ import annotations

import json
import keyword
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

HERE = Path(__file__).resolve().parent
CONTRACT_DIR = HERE / "courier"
CONTRACT_FILE = CONTRACT_DIR / "openapi" / "courier-api.yaml"
EVENT_SCHEMAS = "schemas/webhooks/v2"
EVENT_FIXTURES = "fixtures/webhooks/v2"
OUTPUT_DIR = HERE.parent / "src" / "waysdrop" / "courier"

# The SDK opens these itself: a caller gets `data` or a `CourierError`.
ENVELOPES = ("ApiSuccessResponse", "ApiErrorResponse")
ERROR_CODES = "CourierErrorCode"
# Objects we receive that the contract says to send back: typed as what we send,
# so that `"location": practice["standHere"]` type-checks.
SENT_BACK = {"PracticeHelpStandHere": "RiderLocation", "PracticeHelpStandTooFar": "RiderLocation"}

HEADER = (
    "# Made by contract/generate.py from the API contract. Do not edit: run `python contract/generate.py`.\n"
    "# fmt: off\n"
)

Schema = Dict[str, Any]


def read_contract() -> Schema:
    contract: Schema = yaml.safe_load(CONTRACT_FILE.read_text(encoding="utf-8"))
    return contract


def read_json(path: Path) -> Schema:
    value: Schema = json.loads(path.read_text(encoding="utf-8"))
    return value


def operations_of(contract: Schema) -> List[Tuple[str, str, str, Schema]]:
    """`(operationId, METHOD, path, operation)`, in the contract's order."""
    return [
        (operation["operationId"], method.upper(), path, operation)
        for path, methods in contract["paths"].items()
        for method, operation in methods.items()
    ]


def events_of(contract: Schema) -> List[Tuple[str, str, str]]:
    """`(type, summary, description)`, in the contract's order."""
    return [(kind, hook["post"]["summary"], hook["post"]["description"]) for kind, hook in contract["webhooks"].items()]


def deref(contract: Schema, node: Schema) -> Schema:
    """Follows a local `$ref`."""
    if "$ref" not in node:
        return node
    at: Any = contract
    for key in node["$ref"][len("#/") :].split("/"):
        at = at[key]
    result: Schema = at
    return result


def answer_of(operation: Schema) -> Tuple[int, Any, Schema]:
    """`(status, example body, schema of data)` of the success answer."""
    status, response = next((s, r) for s, r in operation["responses"].items() if str(s).startswith("2"))
    media = response["content"]["application/json"]
    return int(status), media["example"], media["schema"]["allOf"][1]["properties"]["data"]


def body_of(operation: Schema) -> Optional[Tuple[str, Schema, Any]]:
    """`(content type, schema, example)` of the request body."""
    content = operation.get("requestBody", {}).get("content")
    if not content:
        return None
    ((kind, media),) = content.items()
    return kind, media["schema"], media.get("example")


def snake(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def pascal(name: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in re.split(r"[._]", name))


def error_codes_of(contract: Schema) -> List[Tuple[str, int, str, str]]:
    """`(code, status, meaning, what to do)` from the table in the contract."""
    schema = contract["components"]["schemas"][ERROR_CODES]
    rows = {
        m[1]: (m[1], int(m[2]), m[3], m[4])
        for m in re.finditer(r"^\| `(\w+)` \| (\d+) \| (.+?) \| (.+?) \|$", schema["description"], re.M)
    }
    missing = [code for code in schema["enum"] if code not in rows]
    if missing:
        raise ValueError(f"not in the table: {missing}")
    return [rows[code] for code in schema["enum"]]


# ------------------------------------------------------------------- text


# Each operation's name in the contract, with the Python method's name.
METHOD_NAMES: Dict[str, str] = {}


def in_python(text: str) -> str:
    """The contract's words, naming the Python methods: `getJob` becomes `get_job`."""
    return re.sub(r"`(\w+)`", lambda m: f"`{METHOD_NAMES.get(m[1], m[1])}`", text)


def docstring(text: str, pad: str = "") -> str:
    lines = in_python(text).strip().replace("\\", "\\\\").replace('"""', '\\"\\"\\"').split("\n")
    if len(lines) == 1 and not lines[0].endswith('"'):
        return f'{pad}"""{lines[0]}"""\n'
    body = "".join(f"{pad}{line}".rstrip() + "\n" for line in lines[1:])
    return f'{pad}"""{lines[0]}\n{body}{pad}"""\n'


def comment(text: str, pad: str = "") -> str:
    return "".join(f"{pad}# {line}".rstrip() + "\n" for line in in_python(text).strip().split("\n"))


def literal(values: List[Any]) -> str:
    return "Literal[" + ", ".join(json.dumps(v) if isinstance(v, str) else repr(v) for v in values) + "]"


# ------------------------------------------------------------------ types

SCALARS = {"string": "str", "integer": "int", "number": "float", "boolean": "bool", "null": "None"}


class Types:
    """Collects the definitions, each one after what it uses."""

    def __init__(self, contract: Schema) -> None:
        self.contract = contract
        self.schemas: Schema = contract["components"]["schemas"]
        self.defs: Dict[str, str] = {}
        self._open: Set[str] = set()
        self.request_names = self._request_schemas()

    def _request_schemas(self) -> Set[str]:
        """The component schemas a request body reaches: we send them, so their enums are closed."""
        seen: Set[str] = set()

        def visit(node: Any) -> None:
            if isinstance(node, list):
                for item in node:
                    visit(item)
            if not isinstance(node, dict):
                return
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                if name not in seen:
                    seen.add(name)
                    visit(self.schemas[name])
            for value in node.values():
                visit(value)

        for _, _, _, operation in operations_of(self.contract):
            body = body_of(operation)
            if body:
                visit(body[1])
        return seen

    def add(self, name: str, code: str) -> None:
        if self.defs.get(name, code) != code:
            raise ValueError(f"two different types are named {name}")
        self.defs[name] = code

    def component(self, name: str) -> str:
        if name in self.defs:
            return name
        if name in self._open:
            raise ValueError(f"{name} contains itself")
        self._open.add(name)
        schema = self.schemas[name]
        # A named enum is the list we know; `str` is added where we receive it.
        if "enum" in schema:
            self.add(name, f"{name} = {literal(schema['enum'])}\n" + docstring(schema.get("description", name)))
        elif schema.get("type") == "object" and "properties" in schema:
            self.typed_dict(name, schema, answer=name not in self.request_names)
        else:
            text = self.of(schema, name, answer=True)
            self.add(name, f"{name} = {text}\n" + docstring(schema.get("description", name)))
        self._open.discard(name)
        return name

    def of(self, schema: Schema, name: str, answer: bool) -> str:
        """One schema as a Python type. `name` is what an object written inline gets.
        `answer`: a value we receive, whose enums stay open for newer values."""
        if "$ref" in schema:
            ref = schema["$ref"]
            if ref.endswith("/envelope.json"):
                self.events()
                return "CourierEvent"
            target = ref.split("/")[-1]
            self.component(target)
            return f"Union[{target}, str]" if answer and "enum" in self.schemas[target] else target
        if "const" in schema:
            return literal([schema["const"]])
        if "enum" in schema:
            words = [v for v in schema["enum"] if v is not None]
            text = literal(words)
            text = f"Union[{text}, str]" if answer else text
            return f"Optional[{text}]" if None in schema["enum"] else text
        choice = schema.get("anyOf") or schema.get("oneOf")
        if choice:
            parts = [self.of(s, name, answer) for s in choice if s.get("type") != "null"]
            text = parts[0] if len(parts) == 1 else f"Union[{', '.join(parts)}]"
            return f"Optional[{text}]" if len(parts) < len(choice) else text
        if "contentMediaType" in schema:
            return "CourierFile"
        kind = schema.get("type")
        if isinstance(kind, list):
            parts = [self.of({**schema, "type": k}, name, answer) for k in kind if k != "null"]
            if len(parts) != 1 or "null" not in kind:
                raise ValueError(f"unknown schema {schema}")
            return f"Optional[{parts[0]}]"
        if kind == "array":
            item = name[:-1] if name.endswith("s") else f"{name}Item"
            return f"List[{self.of(schema['items'], item, answer)}]"
        if kind == "object":
            if "properties" not in schema:
                return "Dict[str, Any]"
            if name in SENT_BACK:
                return self.sent_back(schema, SENT_BACK[name])
            self.typed_dict(name, schema, answer)
            return name
        if kind in SCALARS:
            return SCALARS[kind]
        raise ValueError(f"unknown schema {schema}")

    def sent_back(self, schema: Schema, target: str) -> str:
        """`target`, after checking that the received object really is one."""
        wanted = self.schemas[target]
        fields = set(schema["properties"])
        if not (set(wanted["required"]) <= set(schema["required"]) and fields <= set(wanted["properties"])):
            raise ValueError(f"an object is no longer a {target}: {sorted(fields)}")
        return self.component(target)

    def typed_dict(self, name: str, schema: Schema, answer: bool) -> None:
        required = set(schema.get("required", []))
        fields: List[Tuple[str, str, str]] = []
        for field, sub in schema["properties"].items():
            text = self.of(sub, name + pascal(field), answer)
            if field not in required:
                text = f"NotRequired[{text}]"
            fields.append((field, text, sub.get("description", "")))
        about = schema.get("description", "")
        if any(keyword.iskeyword(f) or not f.isidentifier() for f, _, _ in fields):
            # A name such as `from` can't be written in a class.
            rows = "".join(
                (comment(note, "        ") if note else "") + f"        {json.dumps(f)}: {t},\n"
                for f, t, note in fields
            )
            code = f'{name} = TypedDict(\n    "{name}",\n    {{\n{rows}    }},\n)\n'
            code += docstring(about or name)
        else:
            code = f"class {name}(TypedDict):\n"
            if about:
                code += docstring(about, "    ") + "\n"
            for field, text, note in fields:
                code += f"    {field}: {text}\n" + (docstring(note, "    ") if note else "")
        self.add(name, code)

    # -------------------------------------------------------------- events

    def events(self) -> None:
        """One type for each event, and `CourierEvent` over all of them."""
        if "CourierEvent" in self.defs:
            return
        envelope = read_json(CONTRACT_DIR / EVENT_SCHEMAS / "envelope.json")["properties"]
        self.add(
            "CourierEventAccount",
            "class CourierEventAccount(TypedDict):\n"
            '    """The Waysdrop account your webhook address belongs to."""\n\n'
            "    id: str\n",
        )
        names: List[str] = []
        for kind, summary, description in events_of(self.contract):
            schema = read_json(CONTRACT_DIR / EVENT_SCHEMAS / f"{kind}.v1.json")
            name = f"{pascal(kind)}Event"
            self.typed_dict(f"{name}Object", schema["$defs"]["Object"], answer=True)
            self.add(
                f"{name}Data",
                f"class {name}Data(TypedDict):\n"
                f"    object: {name}Object\n"
                '    """The job, rider or vehicle, as it is after the change."""\n'
                "    previous: NotRequired[Dict[str, Any]]\n"
                '    """Only the changed fields, when known."""\n',
            )
            code = f"class {name}(TypedDict):\n" + docstring(f"`{kind}`: {summary}\n\n{description}", "    ") + "\n"
            for field, text, note in (
                (
                    "id",
                    "str",
                    "`evt_` and a UUID. The same event can come twice, with the same id: skip one you have handled.",
                ),
                ("type", literal([kind]), "What happened."),
                ("apiVersion", 'Union[Literal["2026-11-25"], str]', "The shape of the body."),
                ("createdAt", "str", envelope["createdAt"]["description"]),
                ("livemode", "bool", "True: a real job. False: a practice job."),
                ("account", "CourierEventAccount", "The Waysdrop account your webhook address belongs to."),
                (
                    "sequence",
                    "int",
                    "Goes up for each job, rider or vehicle (`data.object.id`). Skip an event lower than "
                    "the last one you used. It can jump.",
                ),
                ("data", f"{name}Data", ""),
            ):
                code += f"    {field}: {text}\n" + (docstring(note, "    ") if note else "")
            self.add(name, code)
            names.append(name)
        kinds = [kind for kind, _, _ in events_of(self.contract)]
        self.add(
            "CourierEventType",
            f"CourierEventType = {literal(kinds)}\n"
            + docstring("The nine event types Waysdrop sends a courier company."),
        )
        self.add(
            "COURIER_EVENT_TYPES",
            "COURIER_EVENT_TYPES: Final[Tuple[CourierEventType, ...]] = (\n"
            + "".join(f"    {json.dumps(k)},\n" for k in kinds)
            + ")\n"
            + docstring("The nine event types Waysdrop sends a courier company."),
        )
        self.add(
            "CourierEvent",
            "CourierEvent = Union[\n"
            + "".join(f"    {n},\n" for n in names)
            + "]\n"
            + docstring(
                'A webhook event. Branch on `event["type"]`, and `event["data"]["object"]` has that '
                "event's fields. New types can appear: do nothing for one you don't know."
            ),
        )


def error_codes(contract: Schema) -> str:
    rows = error_codes_of(contract)
    entries = "".join(
        f"    {json.dumps(code)}: CourierErrorInfo({status}, {json.dumps(meaning)}, {json.dumps(todo)}),\n"
        for code, status, meaning, todo in rows
    )
    return (
        f"{ERROR_CODES} = {literal([code for code, _, _, _ in rows])}\n"
        + docstring("An error code this version of the SDK knows. New ones can appear.")
        + "\n\nclass CourierErrorInfo(NamedTuple):\n"
        + docstring("What one error code means.", "    ")
        + "\n    status: int\n"
        + '    """The HTTP status it comes with."""\n'
        + "    meaning: str\n"
        + "    what_to_do: str\n"
        + f"\n\nCOURIER_ERRORS: Final[Dict[{ERROR_CODES}, CourierErrorInfo]] = {{\n{entries}}}\n"
        + docstring(
            "Every error code of the Courier API: its HTTP status, what it means and what to do. "
            "A newer API can send a code that is not here: go by `status_code` then."
        )
    )


def contract_module(contract: Schema, types: Types) -> Tuple[str, List[str]]:
    """The text of `contract.py`, and the names in it."""
    for name in types.schemas:
        if name not in ENVELOPES and name != ERROR_CODES:
            types.component(name)
    types.events()
    names = sorted([*types.defs, ERROR_CODES, "CourierErrorInfo", "COURIER_ERRORS"])
    module = (
        HEADER
        + '"""Every type, error code and event of the Courier API, with the contract\'s own words."""\n\n'
        + "import sys\n"
        + "from typing import Any, Dict, Final, List, Literal, NamedTuple, Optional, Tuple, Union\n\n"
        + "from waysdrop.courier.files import CourierFile\n\n"
        + "if sys.version_info >= (3, 11):\n"
        + "    from typing import NotRequired, TypedDict\n"
        + "else:\n"
        + "    from typing_extensions import NotRequired, TypedDict\n\n\n"
        + "__all__ = [\n"
        + "".join(f"    {json.dumps(n)},\n" for n in names)
        + "]\n\n\n"
        + error_codes(contract)
        + "\n\n"
        + "\n\n".join(types.defs.values())
    )
    return module, names


# ---------------------------------------------------------------- exports

# What the module offers besides the contract's names, by the file that has it.
HAND_WRITTEN = {
    "waysdrop.courier.client": ("AsyncCourierClient", "CourierClient"),
    "waysdrop.courier.errors": ("CourierCallStopped", "CourierError", "CourierErrorDetails", "is_courier_error"),
    "waysdrop.courier.events": ("construct_courier_event",),
    "waysdrop.courier.files": ("CourierFile",),
    "waysdrop.courier.pages": ("AsyncCourierList", "CourierList"),
    "waysdrop.webhooks": (
        "WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS",
        "WEBHOOK_V2_SIGNATURE_HEADER",
        "WebhookSecretsV2",
        "WebhookSignatureError",
        "WebhookSignatureErrorReason",
        "is_webhook_signature_error",
    ),
}


def import_order(name: str) -> Tuple[int, str]:
    """As `ruff check --select I` wants the names of one import: constants, classes, functions."""
    kind = 0 if name.isupper() else 1 if name[:1].isupper() else 2
    return kind, name.lower()


def init_module(contract_names: List[str]) -> str:
    """`__init__.py`, with every name written out: mypy does not follow `__all__ += other.__all__`."""
    modules = {**HAND_WRITTEN, "waysdrop.courier.contract": contract_names}
    imports = "".join(
        f"from {module} import (\n" + "".join(f"    {name},\n" for name in sorted(names, key=import_order)) + ")\n"
        for module, names in sorted(modules.items())
    )
    exported = sorted(name for names in modules.values() for name in names)
    return (
        HEADER
        + '''"""The Courier API: run your courier company's Waysdrop jobs from your server.

    from waysdrop.courier import CourierClient

It has its own client and its own key (`wsc_`), and everything a courier company
needs is here, webhooks included. Nothing here uses the Partner API client.
"""

'''
        + imports
        + "\n__all__ = [\n"
        + "".join(f"    {json.dumps(name)},\n" for name in exported)
        + "]\n"
    )


# ---------------------------------------------------------------- methods


def method(
    contract: Schema, types: Types, operation_id: str, verb: str, path: str, operation: Schema, is_async: bool
) -> str:
    parameters = [deref(contract, p) for p in operation.get("parameters", [])]
    in_path = [p for p in parameters if p["in"] == "path"]
    in_query = [p for p in parameters if p["in"] == "query"]
    keyed = any(p["name"] == "Idempotency-Key" for p in parameters)
    body = body_of(operation)
    data = answer_of(operation)[2]
    result = types.of(data, f"{pascal(operation_id)}Data", answer=True)
    paged = "page" in deref(contract, data).get("properties", {})

    args = ["self"] + [f"{snake(p['name'])}: str" for p in in_path]
    about_args = [(snake(p["name"]), p["description"]) for p in in_path]
    if body:
        name = types.of(body[1], f"{pascal(operation_id)}Body", answer=False)
        args.append(f"body: {name}")
        schema = deref(contract, body[1])
        notes = schema.get("description", "The request body.")
        about_args.append(("body", f"{notes} A dict with the API's field names: see `{name}`."))
    args.append("*")
    for p in in_query:
        kind = types.of(p["schema"], f"{pascal(operation_id)}{pascal(p['name'])}", answer=False)
        args.append(f"{p['name']}: {kind}" if p.get("required") else f"{p['name']}: Optional[{kind}] = None")
        about_args.append((p["name"], p["description"]))
    options = ["timeout: Optional[float] = None"]
    if not is_async:
        options.append("stop: Optional[threading.Event] = None")
    options.append("correlation_id: Optional[str] = None")
    if keyed:
        options.append("idempotency_key: Optional[str] = None")
    args += options
    passed = ", ".join(f"{o.split(':')[0]}={o.split(':')[0]}" for o in options)

    relative = path[len("/api/courier") :]
    if in_path:
        template = re.sub(r"\{\w+\}", "{}", relative)
        url = f"route({json.dumps(template)}, {', '.join(snake(p['name']) for p in in_path)})"
    else:
        url = json.dumps(relative)
    call = [json.dumps(operation_id), json.dumps(verb), url]
    if in_query:
        call.append("query={" + ", ".join(f"{json.dumps(p['name'])}: {p['name']}" for p in in_query) + "}")
    if body:
        call.append(("upload=body" if body[0].startswith("multipart/") else "json=body"))
    if keyed:
        call.append("keyed=True")
    send = f"Call({', '.join(call)}), Options({passed})"

    if paged:
        item = types.of(deref(contract, data)["properties"]["items"]["items"], "Item", answer=True)
        returns = f"{'Async' if is_async else ''}CourierList[{result}, {item}]"
        line = f'return cast("{returns}", self._list({send}))'
        define = "def"
    else:
        returns = result
        line = f'return cast("{returns}", {"await " if is_async else ""}self._call({send}))'
        define = "async def" if is_async else "def"

    text = f"{operation['summary']}.\n\n"
    text += re.split(r"\n\n(?:\*\*Errors to handle\*\*|Any call can also)", operation["description"])[0].strip()
    if paged:
        loop = "async for" if is_async else "for"
        first = "await " if is_async else ""
        text += (
            f"\n\nNothing is sent until you use it: `{loop} item in ...` gives every item, page after page, "
            f"and `{first}...page()` gives one page."
        )
    if about_args:
        text += "\n\nArgs:\n" + "\n".join(f"    {name}: {note}" for name, note in about_args)
    codes = [c for c in operation["x-error-codes"] if not re.match(r"(API_KEY_|IDEMPOTENCY_)", c)]
    text += "\n\nRaises:\n    CourierError: "
    text += ("Codes to handle: " + ", ".join(f"`{c}`" for c in codes) + ".") if codes else "See its `code`."

    return (
        f"    {define} {snake(operation_id)}(\n        "
        + ",\n        ".join(args)
        + f",\n    ) -> {returns}:\n"
        + docstring(text, "        ")
        + f"        {line}\n"
    )


def methods_module(contract: Schema, types: Types) -> str:
    classes = []
    for is_async, prefix, listed in ((False, "Sync", "CourierList"), (True, "Async", "AsyncCourierList")):
        define = "async def" if is_async else "def"
        code = f"class {prefix}CourierMethods:\n"
        code += docstring("One method for each operation of the Courier API, with the operation's own name.", "    ")
        code += (
            f"\n    {define} _call(self, call: Call, options: Options) -> object:\n"
            "        raise NotImplementedError\n\n"
            f"    def _list(self, call: Call, options: Options) -> {listed}[Any, Any]:\n"
            "        raise NotImplementedError\n\n"
        )
        code += "\n".join(
            method(contract, types, *operation, is_async=is_async) for operation in operations_of(contract)
        )
        classes.append(code)
    body = "\n\n".join(classes)
    code_only = re.sub(r'""".*?"""', "", body, flags=re.S)

    def uses(name: str) -> bool:
        return re.search(rf"\b{name}\b", code_only) is not None

    typing_names = ", ".join(n for n in ("Any", "Literal", "Optional", "Union", "cast") if uses(n))
    used = sorted((name for name in types.defs if uses(name)), key=import_order)
    return (
        HEADER
        + '"""The methods of `CourierClient` and `AsyncCourierClient`."""\n\n'
        + "from __future__ import annotations\n\n"
        + "import threading\n"
        + f"from typing import {typing_names}\n\n"
        + "from waysdrop.courier._transport import Call, Options, route\n"
        + "from waysdrop.courier.contract import (\n"
        + "".join(f"    {n},\n" for n in used)
        + ")\n"
        + "from waysdrop.courier.pages import AsyncCourierList, CourierList\n\n\n"
        + body
    )


def generate() -> Dict[Path, str]:
    """Each made file with its text."""
    contract = read_contract()
    METHOD_NAMES.update((name, snake(name)) for name, _, _, _ in operations_of(contract))
    types = Types(contract)
    # Contract first: the methods only use types it already has.
    module, names = contract_module(contract, types)
    known = set(types.defs)
    methods = methods_module(contract, types)
    if set(types.defs) != known:
        raise ValueError(f"an operation has a type written inline: {sorted(set(types.defs) - known)}")
    return {
        OUTPUT_DIR / "contract.py": module,
        OUTPUT_DIR / "_methods.py": methods,
        OUTPUT_DIR / "__init__.py": init_module(names),
    }


def copy_from(spec: Path, ref: str) -> None:
    """Copies the contract as it is at `ref` of an api-spec checkout. The checkout is only read."""

    def git(*args: str) -> bytes:
        return subprocess.run(["git", "-C", str(spec), *args], check=True, capture_output=True).stdout

    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()

    def copy(path: str) -> None:
        target = CONTRACT_DIR / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git("show", f"{commit}:{path}"))

    copy("openapi/courier-api.yaml")
    copy(f"{EVENT_SCHEMAS}/envelope.json")
    copy(f"{EVENT_FIXTURES}/signature.json")
    for kind, _, _ in events_of(read_contract()):
        copy(f"{EVENT_SCHEMAS}/{kind}.v1.json")
        copy(f"{EVENT_FIXTURES}/{kind}.json")
    source = {"repository": "waysdrop-api-spec", "commit": commit}
    (CONTRACT_DIR / "SOURCE.json").write_text(json.dumps(source, indent=4) + "\n", encoding="utf-8")


def main(arguments: List[str]) -> None:
    if arguments:
        copy_from(Path(arguments[0]).resolve(), arguments[1] if len(arguments) > 1 else "HEAD")
    for path, text in generate().items():
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
