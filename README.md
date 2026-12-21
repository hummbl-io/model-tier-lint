# model-tier-lint

Check a UTF-8 JSON catalog for missing fields, duplicate model IDs and
unknown tiers. The linter runs locally with Python 3.11 or later and uses
only the standard library.

## Usage

Save a JSON array as `catalog.json`.

```json
[
  {"model_id": "example-small", "tier": "T1"},
  {"model_id": "example-large", "tier": "T3"}
]
```

From the repository root, run the following command.

```bash
python -m model_tier_lint lint catalog.json
```

The command returns `0` for a valid catalog and `1` for an invalid or
unreadable file. Diagnostics use zero-based entry numbers. Duplicate ID
errors identify both entries. The CLI prints the file path in its summary
and omits catalog values from diagnostics.

## Catalog rules

- Each entry must be an object. Both `model_id` and `tier` must be nonblank
  strings. Comparisons are exact and case-sensitive.
- Model IDs must be unique. The default tiers are `T1`, `T2` and `T3`.
- Extra fields are allowed. File parsing rejects duplicate keys at any
  depth and numbers that decode to non-finite values.

## Python API

Pass `known_tiers` to replace the default set. An empty set allows no tiers.

```python
from model_tier_lint import lint, lint_file

errors = lint([{"model_id": "example", "tier": "review"}], known_tiers={"review"})
ok, errors = lint_file("catalog.json")
```

`lint` checks the entries in an existing list. Use `lint_file` to detect
duplicate keys before JSON decoding discards them. Read and parse failures
return `(False, errors)` so callers can handle them alongside catalog errors.

## Security

[Report security issues privately](SECURITY.md) using a synthetic catalog.

## License

MIT.
