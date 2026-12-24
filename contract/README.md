# The contract the courier module is built from

`courier/` is a copy of the Courier API contract of `waysdrop-api-spec`: the OpenAPI file, the webhook schemas and the webhook examples. `courier/SOURCE.json` says which commit. Nothing in this folder is in the published package.

- In `src/waysdrop/courier/`, `contract.py` (types, error codes, events), `_methods.py` (the methods of both clients) and `__init__.py` (the module's names) are made from it. Never edit those by hand.
- `tests/test_courier_contract.py` calls every method against it, and fails when a made file is out of date.

When the contract changes (needs `pip install -e ".[dev]"`):

```bash
python contract/generate.py ../waysdrop-api-spec origin/main   # copy it at that ref, then make the files
python contract/generate.py                                    # only make the files again
```

The first form reads the checkout with `git show`: the checkout does not change and needs no branch switch. Then run the tests.
